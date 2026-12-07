"""Add a mode switch without replacing the accepted saved-search UI."""
import ast
from pathlib import Path
import tempfile
IMPORT='from src.scoutiq_multi_role_ui import multi_role_page'
ANCHOR='from src.scoutiq_recruitment_templates_ui import template_panel, save_panel'
PANEL='    saved_search_rows=template_panel(profiles,raw)'
HOOK="    scope=st.radio('Position scope',['Single position','Multiple positions'],horizontal=True,key='recruitment_position_scope')\n    if scope=='Multiple positions':\n        multi_role_page(profiles,raw,open_profile,save_profile_button,metric_name)\n        return"

def patch_source(source):
    ast.parse(source)
    if source.count(ANCHOR)!=1 or source.count(PANEL)!=1: raise ValueError('Expected accepted recruitment templates integration; no changes made')
    if source.count(IMPORT)==source.count(HOOK)==1: return source
    if 'scoutiq_multi_role_ui' in source or 'recruitment_position_scope' in source: raise ValueError('Partial or unknown integration; no changes made')
    result=source.replace(ANCHOR,ANCHOR+'\n'+IMPORT,1).replace(PANEL,HOOK+'\n'+PANEL,1)
    ast.parse(result); return result

def install(root):
    root=Path(root); p=root/'src/scoutiq_criteria_ui.py'
    for name in ('scoutiq_multi_role_ui.py','scoutiq_multi_role_search.py'):
        if not (root/'src'/name).is_file(): raise FileNotFoundError(name)
    data=p.read_bytes(); source=data.decode('utf-8-sig').replace('\r\n','\n'); result=patch_source(source)
    if source==result: print('Already integrated.'); return None
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_multirole_backup_'))/p.name; backup.write_bytes(data)
    if b'\r\n' in data: result=result.replace('\n','\r\n')
    tmp=p.with_suffix('.py.multirole-tmp')
    try:
        tmp.write_bytes(result.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')); tmp.replace(p)
    finally:
        if tmp.exists(): tmp.unlink()
    print(f'Multi-position search integrated. Backup: {backup}'); return backup
if __name__=='__main__': install(Path(__file__).resolve().parents[1])
