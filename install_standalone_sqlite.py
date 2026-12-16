"""Patch the verified ScoutIQ storage modules in place; keep original PG importer."""
import argparse
import ast
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil

MARKER='# scoutiq-standalone-sqlite-v1'
ROOT=Path(__file__).resolve().parent

def replace(s,a,b):
    if s.count(a)!=1: raise ValueError('Expected exactly one source anchor: '+a[:100])
    return s.replace(a,b,1)

def guard_init(s):
    a='    def initialize(self):\n'
    return replace(s,a,a+'        if self.connect is connect_workspace:\n            return initialize_workspace()\n')

def remove_setup(s,next_anchor):
    start=s.index("    with st.expander('Database setup'")
    end=s.index(next_anchor,start)
    return s[:start]+s[end:]

def patch(path,s):
    if MARKER in s: return s
    name=path.name
    if name=='scoutiq_watchlists.py':
        s=replace(s,'import os\n','import os\nfrom src.scoutiq_workspace import connect_workspace, initialize_workspace\n')
        s=replace(s,'def __init__(self, connect=connect_postgres):','def __init__(self, connect=connect_workspace):')
        s=guard_init(s)
        s=s.replace('Local PostgreSQL watchlists.','Local SQLite watchlists (legacy PostgreSQL connector for migration).').replace('One short transaction per operation; psycopg context commits or rolls back.','One short transaction per operation; default storage is SQLite.')
    elif name=='scoutiq_shadow_squads.py':
        s=replace(s,'class SquadStore:', 'from src.scoutiq_workspace import connect_workspace, initialize_workspace\n\n\nclass SquadStore:')
        s=replace(s,'            from src.scoutiq_watchlists import connect_postgres\n            connect=connect_postgres','            connect=connect_workspace')
        s=guard_init(s)
    elif name=='scoutiq_recruitment_templates.py':
        s=replace(s,'class RecruitmentTemplateStore(WatchlistStore):','from src.scoutiq_workspace import connect_workspace, initialize_workspace\n\n\nclass RecruitmentTemplateStore(WatchlistStore):')
        s=guard_init(s).replace('local PostgreSQL persistence','local SQLite persistence')
    elif name=='scoutiq_watchlists_ui.py':
        s=remove_setup(s,'    try:\n        lists = store.lists()')
        s=replace(s,"        st.info('First use: configure your PostgreSQL connection, then open Database setup and initialize the watchlist tables.')\n",'')
        s=s.replace('Check PostgreSQL, connection settings, and schema permissions.','Check local workspace file access and disk space.')
    elif name=='scoutiq_shadow_squads_ui.py':
        s=remove_setup(s,'    try: rows=store.lists()')
        s=s.replace("; st.info('Initialize the shadow squad table before first use.')",'').replace('Check PostgreSQL, connection settings and permissions.','Check local workspace file access and disk space.')
    elif name=='scoutiq_recruitment_templates_ui.py':
        start=s.index('def _initialize(store):');end=s.index('def _rename_or_duplicate',start);s=s[:start]+s[end:]
        start=s.index("        if not st.checkbox('Enable saved searches (local PostgreSQL)'");end=s.index('        try: rows=store.lists()',start)
        s=s[:start]+"        store=RecruitmentTemplateStore()\n"+s[end:]
        s=s.replace('Check the local PostgreSQL connection and initialization.','Check local workspace file access and disk space.').replace('Initialize the table once and check your PostgreSQL environment.','Check local workspace file access and disk space.')
    elif name=='scoutiq_shadow_quick_add_ui.py':
        s=replace(s,'Check PostgreSQL and initialize the shadow squad table on the Shadow squads page.','Check local workspace file access and disk space.')
    elif name=='README.md':
        s=replace(s,'and configured PostgreSQL databases for database-backed features.','and local runtime assets. Watchlists, shadow squads and saved searches use SQLite, automatically created under `data/processed/scoutiq_workspace.sqlite` on first use; no PostgreSQL service or password is required for those features.')
        s=s.replace('matching local data, pretrained model/catalogue artifacts, and local runtime assets.','matching local data and pretrained model/catalogue artifacts.')
        anchor='## Data attribution'
        s=replace(s,anchor,'## Existing recruitment workspace\n\nExisting PostgreSQL users can transfer their saved watchlists, notes, shadow squads and search templates once using `python scripts/migrate_recruitment_workspace.py` (preview), then `python scripts/migrate_recruitment_workspace.py --apply`. Use the original PostgreSQL connection credentials for this optional migration only. It refuses to overwrite nonempty SQLite storage and never changes the PostgreSQL source. Run before creating new saved records. PostgreSQL may still be used for historical ETL/development.\n\n'+anchor)
        return s.rstrip()+'\n\n<!-- scoutiq-standalone-sqlite-v1 -->\n'
    else: raise ValueError(name)
    s=s.rstrip()+'\n\n'+MARKER+'\n';ast.parse(s);return s

PATHS=['src/scoutiq_watchlists.py','src/scoutiq_shadow_squads.py','src/scoutiq_recruitment_templates.py','src/scoutiq_watchlists_ui.py','src/scoutiq_shadow_squads_ui.py','src/scoutiq_recruitment_templates_ui.py','src/scoutiq_shadow_quick_add_ui.py','README.md']

def install(root,dry=False):
    if not (root/'streamlit_app_v4.py').is_file(): raise ValueError('Extract into the ScoutIQ project root first.')
    for path in ('src/scoutiq_workspace.py','scripts/migrate_recruitment_workspace.py','tests/test_scoutiq_sqlite_workspace.py'):
        if not (root/path).is_file(): raise FileNotFoundError(path)
    changes=[]
    for rel in PATHS:
        p=root/rel; raw=p.read_bytes();bom=raw.startswith(b'\xef\xbb\xbf');s=raw.decode('utf-8-sig').replace('\r\n','\n');new=patch(p,s) if (MARKER not in s and '<!-- scoutiq-standalone-sqlite-v1 -->' not in s) else s
        if new==s: continue
        out=new.replace('\n','\r\n') if b'\r\n' in raw else new
        changes.append((p,raw,out.encode('utf-8-sig' if bom else 'utf-8')))
    print('Files to patch:',*[str(p.relative_to(root)) for p,_,_ in changes],sep='\n  ')
    if dry or not changes: return
    backup=root/'data'/'processed'/'sqlite_install_backups'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    for p,raw,_ in changes:
        q=backup/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(raw)
    try:
        for p,_,out in changes: p.write_bytes(out)
    except Exception:
        for p,raw,_ in changes: p.write_bytes(raw)
        raise
    print('Backups:',backup)
    print('Installation complete. Migrate existing PostgreSQL records before creating new SQLite records.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--dry-run',action='store_true');a=ap.parse_args();install(ROOT,a.dry_run)
