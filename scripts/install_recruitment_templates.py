"""Add template hooks to the existing recruitment UI; leave signed modules alone."""
import ast
from pathlib import Path
import tempfile

IMPORT='from src.scoutiq_recruitment_templates import capture_settings\nfrom src.scoutiq_recruitment_templates_ui import template_panel, save_panel'
ANCHOR='from src.scoutiq_recruitment_weights import Preference'
FIRST='    a,b,c=st.columns(3)'
PANEL='    saved_search_rows=template_panel(profiles,raw)'
SEARCH='    results, audit=search_profiles(raw,profiles,role=role,season=season,metric=metric,direction=direction,criteria=criteria,leagues=leagues,min_minutes=mins,max_age=max_age,exclude_ended=exclude,distinct_players=distinct,top_k=top,rank_by_fit=fit,preferences=preferences)'
SAVE='    if saved_search_rows is not None:\n        settings=capture_settings(role=role,season=season,leagues=leagues,min_minutes=mins,max_age=max_age,exclude_ended=exclude,distinct_players=distinct,top_k=top,mode=mode,criteria=criteria,preferences=preferences,metric=metric,direction=direction,rank_by_fit=fit)\n        save_panel(settings,saved_search_rows)'


def patch_source(source):
    tree=ast.parse(source)
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='recruitment_criteria_page']
    if len(nodes)!=1: raise ValueError('Unrecognized recruitment page; no changes made')
    n=nodes[0]; lines=source.splitlines(keepends=True); body=''.join(lines[n.lineno-1:n.end_lineno])
    if source.splitlines().count(ANCHOR)!=1 or body.splitlines().count(SEARCH)!=1 or FIRST not in body.splitlines():
        raise ValueError('Expected accepted weighted recruitment UI; no changes made')
    if source.count(IMPORT)==body.count(PANEL)==body.count(SAVE)==1: return source
    if any(x in source for x in ('scoutiq_recruitment_templates','template_panel(', 'save_panel(', 'saved_search_rows')):
        raise ValueError('Partial or unknown template integration; no changes made')
    body=body.replace(FIRST+'\n',PANEL+'\n'+FIRST+'\n',1).replace(SEARCH,SAVE+'\n'+SEARCH,1)
    lines[n.lineno-1:n.end_lineno]=body.splitlines(keepends=True)
    result=''.join(lines).replace(ANCHOR+'\n',ANCHOR+'\n'+IMPORT+'\n',1)
    if result.count(IMPORT)!=1 or result.count(PANEL)!=1 or result.count(SAVE)!=1: raise ValueError('Could not insert exact template hooks')
    ast.parse(result); return result


def install(root):
    root=Path(root); path=root/'src/scoutiq_criteria_ui.py'
    for f in ('src/scoutiq_recruitment_templates.py','src/scoutiq_recruitment_templates_ui.py','sql/03_create_recruitment_templates.sql'):
        if not (root/f).is_file(): raise FileNotFoundError(f)
    data=path.read_bytes(); source=data.decode('utf-8-sig').replace('\r\n','\n'); result=patch_source(source)
    if result==source:
        print('Recruitment templates already integrated; no changes made.'); return None
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_templates_backup_'))/path.name; backup.write_bytes(data)
    if b'\r\n' in data: result=result.replace('\n','\r\n')
    tmp=path.with_suffix('.py.templates-tmp')
    try:
        tmp.write_bytes(result.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')); tmp.replace(path)
    finally:
        if tmp.exists(): tmp.unlink()
    print(f'Recruitment templates integrated. Original UI backup: {backup}'); return backup

if __name__=='__main__': install(Path(__file__).resolve().parents[1])
