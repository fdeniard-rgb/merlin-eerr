import hashlib, os, json
from pathlib import Path
from cryptography.fernet import Fernet

_fernet = None

def _get_fernet():
    global _fernet
    if _fernet is None:
        key_path = Path(__file__).parent.parent / 'datos' / 'fernet.key'
        _fernet = Fernet(key_path.read_bytes().strip())
    return _fernet

def compute_sha256(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def register_file(con, filepath: str, original_name: str = None) -> str:
    """Compute SHA-256 of filepath and store in file_integrity table. Returns hash."""
    sha = compute_sha256(filepath)
    size = os.path.getsize(filepath)
    fn = original_name or os.path.basename(filepath)
    ext = Path(fn).suffix.lower()
    ftype = 'excel' if ext in ('.xlsx', '.xls') else 'pdf' if ext == '.pdf' else 'other'
    con.execute('''
        INSERT INTO file_integrity(filepath, filename, file_type, sha256_hash, file_size)
        VALUES(?,?,?,?,?)
        ON CONFLICT(filepath) DO UPDATE SET
            filename=excluded.filename, sha256_hash=excluded.sha256_hash,
            file_size=excluded.file_size,
            registered_at=strftime('%Y-%m-%dT%H:%M:%S','now'),
            last_verified_at=NULL, verified_ok=NULL
    ''', (filepath, fn, ftype, sha, size))
    return sha

def verify_all(con) -> list:
    """Re-verify hashes of all registered files. Returns list of result dicts."""
    rows = con.execute('SELECT * FROM file_integrity ORDER BY registered_at DESC').fetchall()
    results = []
    for row in rows:
        try:
            current = compute_sha256(row['filepath'])
            ok = current == row['sha256_hash']
        except FileNotFoundError:
            current = None
            ok = False
        con.execute(
            "UPDATE file_integrity SET last_verified_at=strftime('%Y-%m-%dT%H:%M:%S','now'), verified_ok=? WHERE id=?",
            (1 if ok else 0, row['id'])
        )
        results.append({**dict(row), 'current_hash': current, 'ok': ok})
    con.commit()
    return results

def list_files(con) -> list:
    return [dict(r) for r in con.execute('SELECT * FROM file_integrity ORDER BY registered_at DESC').fetchall()]

def compute_db_hash(con) -> str:
    """Hash of critical financial tables for integrity snapshot."""
    h = hashlib.sha256()
    for tbl in ('pl_monthly', 'pl_budget', 'exchange_rates', 'ipc_monthly'):
        try:
            rows = con.execute(f'SELECT * FROM {tbl} ORDER BY rowid').fetchall()
            h.update(json.dumps([list(r) for r in rows], default=str).encode())
        except Exception:
            pass
    return h.hexdigest()

def encrypt_file(filepath: str) -> str:
    """Encrypt file in-place (replaces original with .enc). Returns new path."""
    f = _get_fernet()
    data = open(filepath, 'rb').read()
    enc_path = filepath + '.enc'
    with open(enc_path, 'wb') as out:
        out.write(f.encrypt(data))
    os.remove(filepath)
    return enc_path

def decrypt_file(enc_filepath: str, dest_dir: str = None) -> str:
    """Decrypt a .enc file. Returns path to decrypted file."""
    f = _get_fernet()
    data = open(enc_filepath, 'rb').read()
    out_name = os.path.basename(enc_filepath).removesuffix('.enc')
    out_dir = dest_dir or os.path.dirname(enc_filepath)
    out_path = os.path.join(out_dir, out_name)
    with open(out_path, 'wb') as out:
        out.write(f.decrypt(data))
    return out_path
