"""Align legacy regression expectations with the consolidated ScoutIQ UI.
Run from the repository root. Only test files are changed.
"""
import argparse
import ast
from pathlib import Path
import tempfile


def replace_once(s, old, new):
    if old in s:
        if s.count(old) != 1:
            raise ValueError('Ambiguous old test anchor: '+old[:80])
        return s.replace(old,new,1)
    if new in s:
        return s
    raise ValueError('Missing test anchor: '+old[:80])


def navigation(s):
    return replace_once(s,
        '''        self.assertLess(main.index('apply_requested_navigation(st.session_state)'),main.index("st.sidebar.radio('Navigation'"))''',
        '''        self.assertIn('page = sidebar_navigation()',main)
        nav_path=Path(__file__).resolve().parents[1]/'src/scoutiq_navigation_ui.py'
        nav_src=nav_path.read_text(encoding='utf-8-sig')
        nav_methods={n.name:ast.get_source_segment(nav_src,n) for n in ast.parse(nav_src).body if isinstance(n,ast.FunctionDef)}
        sidebar=nav_methods['sidebar_navigation']
        self.assertLess(sidebar.index('sync_navigation(st.session_state)'),sidebar.index('st.sidebar.button('))
        self.assertIn('apply_requested_navigation(state)',nav_methods['sync_navigation'])
        self.assertNotIn("key='nav'",sidebar)''')


def overview(s):
    new_import='from src.scoutiq_navigation_ui import PAGE_GROUP, sync_navigation, EXPANDED_KEY, GROUPS'
    if new_import not in s:
        s=replace_once(s,'from src.scoutiq_overview_launcher import ACTIONS, queue_action',
                       'from src.scoutiq_overview_launcher import ACTIONS, queue_action\n'+new_import)
    s=replace_once(s,
        '''        nav=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Call) and any(k.arg=='key' and isinstance(k.value,ast.Constant) and k.value.value=='nav' for k in n.keywords))
        pages=ast.literal_eval(nav.args[1]); self.assertEqual(len(ACTIONS),5); self.assertEqual(len(set(v[0] for v in ACTIONS.values())),5)''',
        '''        methods={n.name:ast.get_source_segment(source,n) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
        self.assertIn('sidebar_navigation()',methods['main'])
        self.assertIn('overview_launcher()',methods['overview'])
        pages=PAGE_GROUP; self.assertEqual(len(ACTIONS),5); self.assertEqual(len(set(v[0] for v in ACTIONS.values())),5)''')
    s=replace_once(s,
        "            self.assertIn(page,pages); state={'nav':'Overview'}; queue_action(state,action); self.assertEqual(state['nav'],'Overview'); apply_requested_navigation(state); self.assertEqual(state['nav'],page); self.assertNotIn(REQUEST_KEY,state)",
        "            self.assertIn(page,pages); state={'nav':'Overview'}; queue_action(state,action); self.assertEqual(state['nav'],'Overview'); self.assertEqual(sync_navigation(state),page); self.assertEqual(state['nav'],page); self.assertNotIn(REQUEST_KEY,state)\n            group=PAGE_GROUP[page]; self.assertEqual(state[EXPANDED_KEY],group if len(GROUPS[group])>1 else None)")
    s=replace_once(s,
        "        source=(ROOT/'streamlit_app_v4.py').read_text(encoding='utf-8-sig').replace(IMPORT+'\\n','').replace(HOOK+'\\n',''); patched=patch_source(source)",
        "        # Historical installer is tested against its supported pre-consolidation input.\n        source=\"from src.scoutiq_criteria_ui import recruitment_criteria_page\\n\\ndef overview(engine, profiles):\\n    st.title('Recruitment overview')\\n    st.write('Overview statistics')\\n\"; patched=patch_source(source)")
    return s


def recommendations(s):
    return replace_once(s,"nodes['full_profile'].index('Advanced · Similarity-model feature radar')","nodes['full_profile'].index('Similarity model radar')")


def recruitment(s):
    # Click the actual new button; do not bypass the page/editor path.
    return replace_once(s,"'Interpret recruitment request'","'Understand my request'")


def glossary(s):
    return replace_once(s,"self.assertIn('Attribute proxies:',ui)","self.assertIn('Suggested statistics:',ui)")

PATCHES={
 'test_scoutiq_nine_role_navigation.py':navigation,
 'test_scoutiq_overview_launcher.py':overview,
 'test_scoutiq_profile_recommendations.py':recommendations,
 'test_scoutiq_recruitment_ui_render.py':recruitment,
 'test_scoutiq_recruitment_attribute_concepts.py':glossary,
}


def install(root, dry_run=False):
    changes=[]
    for name,fn in PATCHES.items():
        p=root/'tests'/name
        raw=p.read_bytes(); bom=raw.startswith(b'\xef\xbb\xbf'); crlf=b'\r\n' in raw
        s=raw.decode('utf-8-sig').replace('\r\n','\n')
        new=fn(s); ast.parse(new,filename=str(p))
        if fn(new)!=new: raise ValueError('Non-idempotent patch: '+name)
        if new!=s:
            encoded=(new.replace('\n','\r\n') if crlf else new).encode('utf-8-sig' if bom else 'utf-8')
            changes.append((p,raw,encoded))
        print(('Would update' if dry_run else 'Update') if new!=s else 'Already aligned',p.relative_to(root))
    if dry_run or not changes: return
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_regression_backup_'))
    for p,raw,_ in changes: (backup/p.name).write_bytes(raw)
    written=[]
    try:
        for p,raw,new in changes:
            tmp=p.with_suffix('.py.regression-tmp')
            try:
                tmp.write_bytes(new); tmp.replace(p); written.append((p,raw))
            finally:
                if tmp.exists(): tmp.unlink()
    except BaseException:
        for p,raw in written: p.write_bytes(raw)
        raise
    print('Backups:',backup)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    install(Path(__file__).resolve().parent,args.dry_run)
