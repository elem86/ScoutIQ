"""Optional one-time read-only PostgreSQL -> SQLite migration. Never overwrites saved data."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.scoutiq_workspace import TABLES, raw_workspace, workspace_path

COLUMNS={
 'watchlists': ('id','name','created_at','updated_at'),
 'entries': ('id','watchlist_id','comp','season','player_id','position','player_name','last_team','minutes','priority','status','notes','created_at','updated_at'),
 'shadow_squads': ('id','name','plan','revision','created_at','updated_at'),
 'search_templates': ('id','name','settings','created_at','updated_at'),
}

def serialize(v):
    if isinstance(v,datetime):
        if v.tzinfo is None: raise ValueError('Unexpected timestamp without timezone')
        return v.astimezone(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    if isinstance(v,dict): return json.dumps(v,ensure_ascii=False,allow_nan=False)
    return v


def import_rows(path, snapshot):
    if set(snapshot)!=set(TABLES): raise ValueError('Incomplete snapshot')
    with raw_workspace(path) as conn:
        conn.execute('BEGIN IMMEDIATE')
        if conn.execute("SELECT 1 FROM workspace_meta WHERE k='postgres_migrated'").fetchone():
            raise ValueError('Migration already completed. No data changed.')
        if any(conn.execute(f'SELECT 1 FROM {t} LIMIT 1').fetchone() for t in TABLES):
            raise ValueError('SQLite already contains saved records. Refusing to overwrite or merge. Back up and choose a separate empty target if needed.')
        for table in TABLES:
            cols=COLUMNS[table]
            conn.executemany(f'INSERT INTO {table} ({",".join(cols)}) VALUES ({",".join("?" for _ in cols)})',
                             [tuple(serialize(row[c]) for c in cols) for row in snapshot[table]])
        if conn.execute('PRAGMA foreign_key_check').fetchall(): raise ValueError('Imported references failed integrity check')
        counts={t:conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in TABLES}
        if counts!={t:len(snapshot[t]) for t in TABLES}: raise ValueError('Row counts differ')
        conn.execute("INSERT INTO workspace_meta VALUES('postgres_migrated',?)",(datetime.now(timezone.utc).isoformat(),))
    return counts


def read_postgres():
    from src.scoutiq_watchlists import connect_postgres
    from contextlib import closing
    with closing(connect_postgres()) as conn:
        with conn.transaction():
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            out={}
            for t in TABLES:
                exists=conn.execute('SELECT to_regclass(%s) AS relation',('scoutiq_recruitment.'+t,)).fetchone()['relation']
                out[t]=conn.execute(f'SELECT {",".join(COLUMNS[t])} FROM scoutiq_recruitment.{t} ORDER BY id').fetchall() if exists else []
                if not exists: print(f'No source table {t}; treating as empty.')
            return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');p.add_argument('--target',type=Path,default=workspace_path());a=p.parse_args()
    snapshot=read_postgres();print('Source row counts:',{t:len(snapshot[t]) for t in TABLES});print('SQLite target:',a.target)
    if not a.apply: print('Preview only. Run again with --apply to import into an empty workspace.');return
    print('Imported:',import_rows(a.target,snapshot)); print('PostgreSQL source left unchanged.')
if __name__=='__main__': main()
