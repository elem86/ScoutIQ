"""Add match analysis entry point without replacing the existing app."""
import ast
from pathlib import Path
import tempfile

ANCHOR_IMPORT='from src.scoutiq_history_ui import historical_profile_panel'
ANCHOR_CALL='    historical_profile_panel(q, raw, profiles, lambda: load_position_usage(str(ROOT)), open_profile)'
IMPORT='from src.scoutiq_match_ui import match_profile_panel'
CALL='    match_profile_panel(q, ROOT, lambda: load_position_usage(str(ROOT)))'


def patch_source(source):
    tree=ast.parse(source); lines=source.splitlines(keepends=True)
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='full_profile']
    if len(nodes)!=1: raise ValueError('Unrecognized full_profile; no changes made')
    n=nodes[0]; body=''.join(lines[n.lineno-1:n.end_lineno])
    if source.splitlines().count(ANCHOR_IMPORT)!=1 or body.splitlines().count(ANCHOR_CALL)!=1:
        raise ValueError('Accepted historical analysis integration required; no changes made')
    if source.splitlines().count(IMPORT)==body.splitlines().count(CALL)==1: return source
    if 'match_profile_panel' in source: raise ValueError('Partial match analysis integration; no changes made')
    body=body.replace(ANCHOR_CALL+'\n',ANCHOR_CALL+'\n'+CALL+'\n',1)
    lines[n.lineno-1:n.end_lineno]=body.splitlines(keepends=True)
    result=''.join(lines).replace(ANCHOR_IMPORT+'\n',ANCHOR_IMPORT+'\n'+IMPORT+'\n',1)
    if result.splitlines().count(IMPORT)!=1 or result.splitlines().count(CALL)!=1: raise ValueError('Could not insert exact match analysis hooks')
    ast.parse(result); return result


def install(root):
    root=Path(root); path=root/'streamlit_app_v4.py'
    for f in ('src/scoutiq_match_analysis.py','src/scoutiq_match_ui.py'):
        if not (root/f).is_file(): raise FileNotFoundError(f)
    data=path.read_bytes(); source=data.decode('utf-8-sig').replace('\r\n','\n'); result=patch_source(source)
    if result==source:
        print('Match analysis already integrated; no changes made.'); return None
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_match_backup_'))/path.name; backup.write_bytes(data)
    if b'\r\n' in data: result=result.replace('\n','\r\n')
    tmp=path.with_suffix('.py.match-tmp')
    try:
        tmp.write_bytes(result.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')); tmp.replace(path)
    finally:
        if tmp.exists(): tmp.unlink()
    print(f'Match analysis integrated. Original application backup: {backup}'); return backup

if __name__=='__main__': install(Path(__file__).resolve().parents[1])
