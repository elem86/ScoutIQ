"""Add visual-analysis entry points without replacing the installed ScoutIQ app.
Run from the project root. A backup of the existing app is written outside Git.
"""
import ast
from pathlib import Path
import re
import tempfile


IMPORT = 'from src.scoutiq_visual_ui import visual_page, extended_profile_panel'
PROFILE = '    extended_profile_panel(q, raw, profiles)'
DISPATCH = "    if page == 'Visual analysis':\n        visual_page(profiles, raw, open_profile, save_profile_button)\n        return\n"


def patch_source(source):
    tree = ast.parse(source)
    functions = {n.name:n for n in tree.body if isinstance(n, ast.FunctionDef)}
    if not {'main','full_profile'} <= functions.keys():
        raise ValueError('Unrecognized ScoutIQ application structure; nothing changed.')
    lines = source.splitlines(keepends=True)
    main = functions['main']; profile = functions['full_profile']
    main_text = ''.join(lines[main.lineno-1:main.end_lineno])
    prof_text = ''.join(lines[profile.lineno-1:profile.end_lineno])
    already = (IMPORT in source, 'extended_profile_panel(' in prof_text,
               'Visual analysis' in main_text, 'visual_page(' in main_text)
    if all(already):
        # Do not replace any existing visual feature installation.
        return source
    if any(already):
        raise ValueError('Partial or different visual integration already exists; nothing changed.')

    def one(pattern, text, message):
        matches = list(re.finditer(pattern, text, re.M))
        if len(matches) != 1:
            raise ValueError(message + '; nothing changed.')
        return matches[0]

    # Add a single menu option and ensure it receives the same descriptive catalogue.
    nav = one(r"^    page = st\.sidebar\.radio\(['\"]Navigation['\"],.*$", main_text, 'Navigation selector not recognized')
    catalogue = one(r"^    if page in \([^\n]+\):$", main_text, 'Catalogue routing not recognized')
    dispatch = one(r"^    if page == ['\"]Watchlists['\"]:$", main_text, 'Watchlist routing not recognized')
    def insert_option(line):
        return re.sub(r"(['\"])Watchlists\1", "'Visual analysis', 'Watchlists'", line, count=1)
    for match in sorted([nav,catalogue],key=lambda x:x.start(),reverse=True):
        replacement=insert_option(match.group())
        if replacement == match.group(): raise ValueError('Expected Watchlists option not found; nothing changed.')
        main_text = main_text[:match.start()]+replacement+main_text[match.end():]
    main_text = re.sub(r"^    if page == ['\"]Watchlists['\"]:$",lambda m: DISPATCH+m.group(),main_text,count=1,flags=re.M)
    # Put extended charts below the established scouting table and before export.
    anchor = one(r'^    profile_report_panel\([^\n]*$', prof_text, 'Profile report export hook not recognized')
    prof_text = prof_text[:anchor.start()]+PROFILE+'\n'+prof_text[anchor.start():]
    for node, replacement in sorted([(main,main_text),(profile,prof_text)],key=lambda x:x[0].lineno,reverse=True):
        lines[node.lineno-1:node.end_lineno] = replacement.splitlines(keepends=True)
    result=''.join(lines)
    anchor=one(r'^from src\.scoutiq_criteria_ui import recruitment_criteria_page\s*$',result,'Recruitment import not recognized')
    # Preserve existing surrounding lines, not the whitespace captured by regex.
    pos=result.index('\n',anchor.start())
    result=result[:pos+1]+IMPORT+'\n'+result[pos+1:]
    ast.parse(result)
    return result


def install(root):
    root=Path(root)
    path=root/'streamlit_app_v4.py'
    for relative in ('src/scoutiq_visual_ui.py','src/scoutiq_visual_analysis.py'):
        if not (root/relative).is_file(): raise FileNotFoundError(relative)
    data=path.read_bytes()
    text=data.decode('utf-8-sig').replace('\r\n','\n')
    updated=patch_source(text)
    if updated == text:
        print('Visual analysis is already integrated; application left unchanged.')
        return None
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_visual_backup_'))/path.name
    backup.write_bytes(data)
    if b'\r\n' in data: updated=updated.replace('\n','\r\n')
    encoded=updated.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')
    tmp=path.with_suffix('.py.visual-tmp')
    try:
        tmp.write_bytes(encoded)
        tmp.replace(path)
    finally:
        if tmp.exists(): tmp.unlink()
    print(f'Visual analysis integrated. Original application backup: {backup}')
    return backup

if __name__=='__main__':
    install(Path(__file__).resolve().parents[1])
