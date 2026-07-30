"""
Merlin DB Backup — safe online backup using SQLite's backup API.
Backups go to ../datos/backups/merlin_YYYYMMDD_HHMMSS.db
Keeps the last MAX_BACKUPS files (oldest removed first).
"""
import sqlite3, os, re
from pathlib import Path
from datetime import datetime

DB_PATH      = Path(__file__).parent.parent / 'datos' / 'merlin.db'
BACKUP_DIR   = Path(__file__).parent.parent / 'datos' / 'backups'
MAX_BACKUPS  = 30

def run(label: str = '') -> Path:
    """Create a backup and return the backup path."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts   = datetime.now().strftime('%Y%m%d_%H%M%S')
    slug = f'_{label}' if label else ''
    dest = BACKUP_DIR / f'merlin_{ts}{slug}.db'

    src  = sqlite3.connect(str(DB_PATH))
    dst  = sqlite3.connect(str(dest))
    src.backup(dst)
    dst.close()
    src.close()

    _prune()
    print(f'[Backup] {dest.name}')
    return dest

def _prune():
    """Remove oldest backups when count exceeds MAX_BACKUPS."""
    files = sorted(
        BACKUP_DIR.glob('merlin_*.db'),
        key=lambda p: p.stat().st_mtime
    )
    for old in files[:-MAX_BACKUPS]:
        old.unlink(missing_ok=True)

def list_backups():
    """Return list of backup file info dicts, newest first."""
    files = sorted(
        BACKUP_DIR.glob('merlin_*.db'),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )
    return [
        {
            'name': p.name,
            'size_kb': round(p.stat().st_size / 1024),
            'created_at': datetime.fromtimestamp(p.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
        }
        for p in files
    ]

if __name__ == '__main__':
    path = run('manual')
    print(f'Backup guardado: {path}')
    print()
    print('Backups disponibles:')
    for b in list_backups():
        print(f"  {b['name']}  ({b['size_kb']} KB)  {b['created_at']}")
