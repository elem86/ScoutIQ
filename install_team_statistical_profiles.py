"""Guarded, idempotent ScoutIQ v4 integration. Run from project root."""
from pathlib import Path
import ast
import tempfile
import shutil


def patch_app(text):
    changes=[
        ('from src.scoutiq_pca_maps_ui import pca_page', 'from src.scoutiq_pca_maps_ui import pca_page\nfrom src.scoutiq_team_profiles_ui import team_page, clear_team_cache'),
        ("'PCA player maps', 'Watchlists'", "'PCA player maps', 'Team statistical profiles', 'Watchlists'"),
        ('        load_position_usage.clear()', '        load_position_usage.clear()\n        clear_team_cache()'),
        ("    if page == 'PCA player maps':", "    if page == 'Team statistical profiles':\n        team_page(engine, ROOT, open_profile, save_profile_button)\n        return\n    if page == 'PCA player maps':"),
    ]
    present=[new in text for old,new in changes]
    if all(present): return text
    if any(present): raise ValueError('Partial team page installation; restore the previous app before retrying.')
    for old,new in changes:
        if text.count(old)!=1: raise ValueError('Unexpected app source; missing or ambiguous hook: '+old)
    for old,new in changes: text=text.replace(old,new,1)
    ast.parse(text)
    return text


def main():
    root=Path(__file__).resolve().parent
    target=root/'streamlit_app_v4.py'
    raw=target.read_bytes(); old=raw.decode('utf-8'); newline='\r\n' if b'\r\n' in raw else '\n'
    new=patch_app(old.replace('\r\n','\n'))
    if new==old.replace('\r\n','\n'):
        print('Team statistical profiles already integrated.'); return
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_team_backup_'))/target.name
    shutil.copy2(target,backup)
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
        tmp=Path(f.name); f.write(new.replace('\n',newline).encode('utf-8'))
    tmp.replace(target)
    print('Team statistical profiles installed. Backup:',backup)

if __name__=='__main__': main()
