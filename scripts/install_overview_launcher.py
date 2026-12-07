"""Add a launcher above the existing overview statistics without replacing the app."""
import ast
from pathlib import Path
import tempfile
IMPORT='from src.scoutiq_overview_launcher import overview_launcher'
ANCHOR='from src.scoutiq_criteria_ui import recruitment_criteria_page'
TITLE="    st.title('Recruitment overview')"
HOOK='    overview_launcher()'

def patch_source(source):
    tree=ast.parse(source)
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='overview']
    if len(nodes)!=1 or source.count(ANCHOR)!=1: raise ValueError('Unrecognized app; no changes made')
    n=nodes[0]; lines=source.splitlines(keepends=True); body=''.join(lines[n.lineno-1:n.end_lineno])
    if body.count(TITLE)!=1: raise ValueError('Unrecognized overview; no changes made')
    if source.count(IMPORT)==body.count(HOOK)==1: return source
    if 'scoutiq_overview_launcher' in source or 'overview_launcher(' in source: raise ValueError('Partial integration; no changes made')
    body=body.replace(TITLE,TITLE+'\n'+HOOK,1); lines[n.lineno-1:n.end_lineno]=body.splitlines(keepends=True)
    result=''.join(lines).replace(ANCHOR,ANCHOR+'\n'+IMPORT,1); ast.parse(result); return result

def install(root):
    root=Path(root); p=root/'streamlit_app_v4.py'
    if not (root/'src/scoutiq_overview_launcher.py').is_file(): raise FileNotFoundError('Overview launcher module')
    data=p.read_bytes(); source=data.decode('utf-8-sig').replace('\r\n','\n'); result=patch_source(source)
    if source==result: print('Already integrated.'); return None
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_overview_backup_'))/p.name; backup.write_bytes(data)
    if b'\r\n' in data: result=result.replace('\n','\r\n')
    tmp=p.with_suffix('.py.overview-tmp')
    try:
        tmp.write_bytes(result.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')); tmp.replace(p)
    finally:
        if tmp.exists(): tmp.unlink()
    print(f'Overview launcher integrated. Backup: {backup}'); return backup
if __name__=='__main__': install(Path(__file__).resolve().parents[1])
