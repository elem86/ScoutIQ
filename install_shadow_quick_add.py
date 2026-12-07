"""Guarded, repeatable patch for a ScoutIQ v4 app with Shadow Squads installed."""
from pathlib import Path
import ast

HOOKS = {
 'streamlit_app_v4.py': (
    ("    st.button(label, on_click=request_save, args=(st.session_state, profile_key(row)), key=key)",
     "    st.button(label, on_click=request_save, args=(st.session_state, profile_key(row)), key=key)\n    if st.session_state.get('nav') != 'Shadow squads':\n        from src.scoutiq_shadow_quick_add_ui import quick_add_button\n        quick_add_button(row, key)"),
    ("        table = display_table(hits)\n", "        from src.scoutiq_shadow_quick_add_ui import batch_add_button\n        batch_add_button(hits, scope+'_shadow_results')\n        table = display_table(hits)\n"),
    ("    detailed = display_table(hits)\n", "    from src.scoutiq_shadow_quick_add_ui import batch_add_button\n    batch_add_button(hits, 'similar_players_results')\n    detailed = display_table(hits)\n"),
 ),
 'src/scoutiq_watchlists_ui.py': (
    ("        st.button('Open player profile',on_click=open_profile,args=(k,),key='wl_open_profile')",
     "        st.button('Open player profile',on_click=open_profile,args=(k,),key='wl_open_profile')\n        from src.scoutiq_shadow_quick_add_ui import quick_add_button\n        quick_add_button(row, 'watchlist_inspected_profile')"),
 ),
 'src/scoutiq_criteria_ui.py': (
    ("    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}",
     "    from src.scoutiq_shadow_quick_add_ui import batch_add_button\n    batch_add_button(results, 'single_role_recruitment')\n    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}"),
 ),
 'src/scoutiq_multi_role_ui.py': (
    ("    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}",
     "    from src.scoutiq_shadow_quick_add_ui import batch_add_button\n    batch_add_button(results, 'multi_role_recruitment')\n    lookup={profile_key(r):profile_label(r) for _,r in results.iterrows()}"),
 ),
}


def patch(path, source):
    hooks=HOOKS[path]
    statuses=[source.count(new)==1 for old,new in hooks]
    if all(statuses): return source
    if any(statuses): raise ValueError(f'Partial quick-add installation: {path}. Restore this file before retrying.')
    for old,new in hooks:
        if source.count(old)!=1:
            raise ValueError(f'Unexpected version or ambiguous hook in {path}: {old.strip()}')
        source=source.replace(old,new,1)
    ast.parse(source)
    return source


def prepare(root):
    root=Path(root)
    app=(root/'streamlit_app_v4.py').read_text(encoding='utf-8')
    if "shadow_page(profiles, ROOT, picker, open_profile, save_profile_button)" not in app:
        raise ValueError('Install the original Shadow Squads package first: python install_shadow_squads.py')
    changes={}
    for name in HOOKS:
        path=root/name
        raw=path.read_bytes(); old=raw.decode('utf-8').replace('\r\n','\n')
        new=patch(name,old)
        if old!=new:
            if b'\r\n' in raw: new=new.replace('\n','\r\n')
            changes[path]=(raw,new.encode('utf-8'))
    return changes


def main():
    changes=prepare(Path(__file__).resolve().parent)
    # All four files are checked before writing. Roll back if any write fails.
    written=[]
    try:
        for path,(old,new) in changes.items():
            tmp=path.with_suffix('.shadowquick.tmp')
            tmp.write_bytes(new); tmp.replace(path); written.append(path)
    except Exception:
        for path in reversed(written): path.write_bytes(changes[path][0])
        raise
    print(f'Shadow squad quick-add installed ({len(changes)} files changed). Restart Streamlit.')

if __name__=='__main__': main()
