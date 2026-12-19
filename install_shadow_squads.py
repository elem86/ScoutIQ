"""Guarded, idempotent integration of Shadow Squads into the current v4 app."""
from pathlib import Path
import ast

HOOKS = (
 ('from src.scoutiq_team_profiles_ui import team_page, clear_team_cache',
  'from src.scoutiq_team_profiles_ui import team_page, clear_team_cache\nfrom src.scoutiq_shadow_squads_ui import shadow_page'),
 ("'Team statistical profiles', 'Watchlists'], key='nav')", "'Team statistical profiles', 'Shadow squads', 'Watchlists'], key='nav')"),
 ("'Recruitment search','Visual analysis', 'Watchlists'):", "'Recruitment search','Visual analysis', 'Shadow squads', 'Watchlists'):"),
 ("    if page == 'Team statistical profiles':", "    if page == 'Shadow squads':\n        shadow_page(profiles, ROOT, picker, open_profile, save_profile_button)\n        return\n    if page == 'Team statistical profiles':"),
)

def patch(source):
    statuses=[source.count(new)==1 for old,new in HOOKS]
    if all(statuses): return source
    if any(statuses): raise ValueError('Partial Shadow Squads installation; restore the unmodified app before retrying.')
    for old,new in HOOKS:
        if source.count(old)!=1: raise ValueError('Unexpected app version; missing or ambiguous hook: '+old)
        source=source.replace(old,new,1)
    ast.parse(source)
    return source

def main():
    path=Path(__file__).resolve().parent/'streamlit_app_v4.py'
    raw=path.read_bytes(); source=raw.decode('utf-8'); crlf='\r\n' in source
    normalized=source.replace('\r\n','\n'); updated=patch(normalized)
    if updated==normalized: print('Shadow Squads is already installed.'); return
    # Preserve line endings and existing bytes outside the four verified hooks.
    tmp=path.with_suffix('.shadow.tmp'); tmp.write_bytes((updated.replace('\n','\r\n') if crlf else updated).encode('utf-8')); tmp.replace(path)
    print('Shadow Squads installed. Restart Streamlit and initialize its separate table.')
if __name__=='__main__': main()
