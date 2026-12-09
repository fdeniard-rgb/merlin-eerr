"""
Cryptographic helpers:
  - Fernet symmetric encryption for sensitive DB fields (mfa_secret, google_sub)
  - TLS certificate generation for HTTPS
"""
import os, datetime, ipaddress
from pathlib import Path
from cryptography.fernet import Fernet

# ── Paths ──────────────────────────────────────────────────────────────────────
_BASE     = Path(__file__).parent.parent / 'datos'
KEY_FILE  = _BASE / 'fernet.key'
CERT_FILE = _BASE / 'certs' / 'cert.pem'
KEY_PEM   = _BASE / 'certs' / 'key.pem'

_fernet = None


# ── Fernet field encryption ───────────────────────────────────────────────────

def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_load_or_generate_fernet_key())
    return _fernet


def _load_or_generate_fernet_key() -> bytes:
    # 1. Env var (Cloud Run Secret Manager / env var FERNET_KEY)
    env_key = os.environ.get('FERNET_KEY', '').strip()
    if env_key:
        return env_key.encode() if isinstance(env_key, str) else env_key
    # 2. Local file
    _BASE.mkdir(parents=True, exist_ok=True)
    if KEY_FILE.exists():
        return KEY_FILE.read_bytes().strip()
    # 3. Generate and persist locally (dev only — not reachable in Cloud Run without env var)
    key = Fernet.generate_key()
    KEY_FILE.write_bytes(key)
    _chmod(KEY_FILE, 0o600)
    print(f'[Crypto] Fernet key generada: {KEY_FILE}')
    print('[Crypto] ADVERTENCIA: configurar FERNET_KEY como env var en Cloud Run')
    return key


def encrypt_field(value: str) -> str:
    """Encrypt a string field for DB storage. Returns empty string unchanged."""
    if not value:
        return value
    return _get_fernet().encrypt(value.encode()).decode()


def decrypt_field(value: str) -> str:
    """Decrypt a DB field. Falls back to plain value if not encrypted (migration)."""
    if not value:
        return value
    try:
        return _get_fernet().decrypt(value.encode()).decode()
    except Exception:
        return value  # plain text from before encryption was enabled


# ── TLS certificate generation ────────────────────────────────────────────────

def ensure_tls_cert() -> tuple[Path, Path]:
    """Return (cert_path, key_path), generating a self-signed cert if needed."""
    CERT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if CERT_FILE.exists() and KEY_PEM.exists():
        return CERT_FILE, KEY_PEM
    _generate_cert()
    return CERT_FILE, KEY_PEM


def _generate_cert():
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    print('[TLS] Generando certificado TLS auto-firmado...')

    # RSA 2048 private key
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'Merlin Data Quality'),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, 'Internal'),
        x509.NameAttribute(NameOID.COMMON_NAME, 'localhost'),
    ])

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.utcnow())
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=3650))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName('localhost'),
                x509.IPAddress(ipaddress.IPv4Address('127.0.0.1')),
            ]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(digital_signature=True, key_encipherment=True,
                          content_commitment=False, data_encipherment=False,
                          key_agreement=False, key_cert_sign=False,
                          crl_sign=False, encipher_only=False, decipher_only=False),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    CERT_FILE.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    KEY_PEM.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ))
    _chmod(KEY_PEM, 0o600)
    print(f'[TLS] Certificado generado: {CERT_FILE}')
    print(f'[TLS] Clave privada:        {KEY_PEM}')


def install_cert_windows():
    """Attempt to install cert into Windows trusted root store (requires admin)."""
    import subprocess
    try:
        result = subprocess.run(
            ['certutil', '-addstore', '-f', 'Root', str(CERT_FILE)],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            print('[TLS] Certificado instalado en el almacén de confianza de Windows.')
            return True
        else:
            return False
    except Exception:
        return False


def cert_fingerprint() -> str:
    """Return SHA-256 fingerprint of the cert for display."""
    if not CERT_FILE.exists():
        return ''
    try:
        from cryptography import x509 as _x509
        from cryptography.hazmat.primitives import hashes as _h
        cert = _x509.load_pem_x509_certificate(CERT_FILE.read_bytes())
        fp = cert.fingerprint(_h.SHA256()).hex()
        return ':'.join(fp[i:i+2].upper() for i in range(0, len(fp), 2))
    except Exception:
        return ''


# ── File permission helpers ───────────────────────────────────────────────────

def _chmod(path: Path, mode: int):
    try:
        os.chmod(path, mode)
    except Exception:
        pass  # Windows may not support POSIX chmod fully


def harden_data_dir(data_dir: Path):
    """Restrict permissions on the datos/ directory and key files."""
    import stat
    try:
        # On Windows, remove write access for non-owners on sensitive files
        for fname in ('merlin.db', 'fernet.key'):
            p = data_dir / fname
            if p.exists():
                _chmod(p, 0o600)
        certs_dir = data_dir / 'certs'
        if certs_dir.exists():
            _chmod(certs_dir / 'key.pem', 0o600)
    except Exception:
        pass
