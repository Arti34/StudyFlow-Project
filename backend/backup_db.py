"""Make a one-time SQLite-consistent, non-destructive pre-Screen-1 backup.

Call only after the previous API process has been stopped.
Never overwrites an existing backup or modifies the original database.
"""
from pathlib import Path
import sqlite3
from .db import DB_PATH


def main():
    if not DB_PATH.exists():
        print('No existing database to back up. A new local database will be created.')
        return
    target=DB_PATH.parent/'backups'/'studyflow_before_dashboard_v1_2.sqlite3'
    if target.exists():
        print('Existing Screen 1 database backup retained:',target)
        return
    target.parent.mkdir(parents=True,exist_ok=True)
    try:
        with sqlite3.connect(str(DB_PATH)) as source,sqlite3.connect(str(target)) as dest:
            source.backup(dest)
        print('Saved a SQLite-consistent backup:',target)
    except Exception:
        target.unlink(missing_ok=True)
        raise

if __name__=='__main__':main()
