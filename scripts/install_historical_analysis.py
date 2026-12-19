"""Install only the history panel entry point, preserving all existing features."""
import ast
from pathlib import Path
import tempfile

IMPORT='from src.scoutiq_history_ui import historical_profile_panel'
CALL='    historical_profile_panel(q, raw, profiles, lambda: load_position_usage(str(ROOT)), open_profile)'
ANCHOR='    show_recorded_position_usage(q)'


def patch_source(source):
    tree=ast.parse(source)
    profiles=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='full_profile']
    if len(profiles)!=1: raise ValueError('Unrecognized full_profile; no changes made')
    node=profiles[0]; lines=source.splitlines(keepends=True)
    body=''.join(lines[node.lineno-1:node.end_lineno])
    imports=source.splitlines().count(IMPORT); calls=body.splitlines().count(CALL)
    if imports==calls==1: return source
    if imports or calls or 'historical_profile_panel' in source: raise ValueError('Partial history integration; no changes made')
    visual='from src.scoutiq_visual_ui import visual_page, extended_profile_panel'
    if source.splitlines().count(visual)!=1 or 'extended_profile_panel(q, raw, profiles)' not in body:
        raise ValueError('Accepted visual analysis integration required; no changes made')
    if body.splitlines().count(ANCHOR)!=1: raise ValueError('Unrecognized position usage hook; no changes made')
    body=body.replace(ANCHOR+'\n',ANCHOR+'\n'+CALL+'\n',1)
    lines[node.lineno-1:node.end_lineno]=body.splitlines(keepends=True)
    result=''.join(lines).replace(visual+'\n',visual+'\n'+IMPORT+'\n',1)
    if result.splitlines().count(IMPORT)!=1 or result.splitlines().count(CALL)!=1:
        raise ValueError('History hooks not inserted; no changes made')
    ast.parse(result)
    return result


def install(root):
    root=Path(root); path=root/'streamlit_app_v4.py'
    for f in ('src/scoutiq_history.py','src/scoutiq_history_ui.py'):
        if not (root/f).is_file(): raise FileNotFoundError(f)
    data=path.read_bytes(); source=data.decode('utf-8-sig').replace('\r\n','\n'); result=patch_source(source)
    if result==source:
        print('Historical analysis already integrated; no changes made.'); return None
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_history_backup_'))/path.name; backup.write_bytes(data)
    if b'\r\n' in data: result=result.replace('\n','\r\n')
    tmp=path.with_suffix('.py.history-tmp')
    try:
        tmp.write_bytes(result.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')); tmp.replace(path)
    finally:
        if tmp.exists(): tmp.unlink()
    print(f'Historical analysis integrated. Original application backup: {backup}')
    return backup

if __name__=='__main__': install(Path(__file__).resolve().parents[1])
