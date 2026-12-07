"""Run once from repository root AFTER extracting these files there.
Fails closed if expected existing code anchors differ. Does not commit or touch data.
"""
from pathlib import Path
import ast

ROOT=Path(__file__).resolve().parent

def replace(s,old,new):
    if s.count(old)!=1: raise RuntimeError(f'Expected exactly one source anchor: {old[:100]!r}')
    return s.replace(old,new,1)


def patch_app(s):
    if "def _pair_comparison(engine, profiles):" in s: raise RuntimeError("Advanced comparison already installed")
    s=replace(s,'def comparison(engine, profiles):','def _pair_comparison(engine, profiles):')
    s=replace(s,'def main():', '''def comparison(engine, profiles):
    from src.scoutiq_advanced_comparison_ui import comparison_mode
    return comparison_mode(engine, profiles, _pair_comparison, picker=picker,
                           raw_loader=raw_for_ui, profile_card=profile_card,
                           save_profile_button=save_profile_button,
                           show_table=show_table, root=ROOT)


def main():''')
    return s


def patch_navigation(s):
    if "_scoutiq_pair_compare_requested" in s: raise RuntimeError("Advanced comparison navigation already installed")
    return replace(s,'    state[COMPARE_PAIR] = compare_pair(a,b)', '''    state[COMPARE_PAIR] = compare_pair(a,b)
    state['_scoutiq_pair_compare_requested'] = True
    state.pop('_scoutiq_group_compare_request', None)''')


def patch_watchlists(s):
    if "request_group_comparison" in s: raise RuntimeError("Advanced comparison watchlist integration already installed")
    anchor="    st.button('Open player comparison',on_click=request_comparison,args=(st.session_state,*pair),key='wl_compare')"
    return replace(s,anchor,anchor+'''
    from src.scoutiq_advanced_comparison import request_group_comparison
    st.markdown('**Advanced comparison (up to five profiles)**')
    group_ids = st.multiselect('Add up to four same-position saved profiles', list(same_role),
                              format_func=same_role.__getitem__, max_selections=4,
                              key=f'wl_group_{entry_id}')
    group = [k] + [entry_key(e) for eid in group_ids for e in entries if e['id']==eid]
    st.button('Open advanced comparison', disabled=len(group)<2,
              on_click=request_group_comparison, args=(st.session_state, group),
              key=f'wl_group_compare_{entry_id}')''')


def main():
    targets={'streamlit_app_v4.py':patch_app,'src/scoutiq_watchlist_navigation.py':patch_navigation,'src/scoutiq_watchlists_ui.py':patch_watchlists}
    patched={}
    for rel,func in targets.items():
        path=ROOT/rel; text=path.read_text(encoding='utf-8')
        new=func(text); ast.parse(new,filename=rel); patched[path]=new
    for path,text in patched.items(): path.write_text(text,encoding='utf-8')
    print('Advanced comparison installed. Run regression tests before launching Streamlit.')

if __name__=='__main__': main()
