"""Apply a presentation-only patch to installed ScoutIQ apps; preserve other features."""
import ast
from pathlib import Path
import re
import tempfile

STYLE = '''<style>
/* ScoutIQ UI polish v1 — presentation only */
[data-testid="stAppViewContainer"] h1 {
    border-left: 5px solid #20bda5; padding-left: .65rem;
}
[data-testid="stMainBlockContainer"] h2 {
    border-bottom: 1px solid #209e9b55; padding-bottom: .3rem;
}
[data-testid="stMetric"] {
    border: 1px solid #209e9b45; border-top: 3px solid #20bda5;
    border-radius: 10px; padding: .65rem .7rem;
    background: linear-gradient(135deg, #20bda510, transparent 80%);
    min-width: 0; box-sizing: border-box;
}
[data-testid="stColumn"]:nth-of-type(3n+2) [data-testid="stMetric"] {
    border-top-color: #6399eb; background: linear-gradient(135deg, #6399eb15, transparent 80%);
}
[data-testid="stColumn"]:nth-of-type(3n) [data-testid="stMetric"] {
    border-top-color: #d7a64b; background: linear-gradient(135deg, #d7a64b13, transparent 80%);
}
[data-testid="stMetricValue"] {font-weight: 650; font-size: clamp(1.15rem, 2vw, 1.8rem);}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 12px;}
[data-testid="stSidebar"] {border-right: 1px solid #209e9b44;}
[data-testid="stSidebar"] h1 {border-left: 4px solid #20bda5; padding-left: .55rem;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: #20bda51c; border-left: 3px solid #20bda5;
    border-radius: 5px; padding: .3rem .45rem;
}
[data-testid="stExpander"] details {border-color: #6399eb44;}
</style>'''
MARKER = 'ScoutIQ UI polish v1'


def patch_source(source):
    """Recognize the shared header and existing style, otherwise refuse to patch."""
    tree = ast.parse(source)
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    if not {'profile_card', 'main'} <= funcs.keys():
        raise ValueError('Unrecognized application structure; no files changed.')
    lines = source.splitlines(keepends=True)
    card = funcs['profile_card']
    main = funcs['main']
    card_text = ''.join(lines[card.lineno-1:card.end_lineno])
    main_text = ''.join(lines[main.lineno-1:main.end_lineno])
    if MARKER in source:
        if 'portrait_for(' in card_text or 'portrait-placeholder' in card_text:
            raise ValueError('Partial UI polish detected; no files changed.')
        return source
    pattern = (r'^        pic, info = st\.columns\(\[1, 5\]\)\n'
               r'        with pic:\n(?P<portrait>(?:            [^\n]*\n)+?)'
               r'        with info:\n(?P<info>(?:            [^\n]*\n)+)')
    match = re.search(pattern, card_text, re.M)
    if not match or 'portrait_for(' not in match['portrait'] or 'portrait-placeholder' not in match['portrait']:
        raise ValueError('Expected portrait layout not found; no files changed.')
    # Dedent the information column to occupy the entire profile card.
    info = ''.join(line[4:] for line in match['info'].splitlines(keepends=True))
    old_age = "        b.metric('Season-start age', age_label(row))"
    if info.count(old_age) != 1:
        raise ValueError('Expected age display not found; no files changed.')
    info = info.replace(old_age, "        age, sep, status = age_label(row).partition(' (')\n"
                        "        b.metric('Season-start age', age)\n"
                        "        if sep:\n            b.caption(status.rstrip(')'))")
    old_note = "        st.caption('Archetype describes a historical cluster, not every individual metric. Winger similarity uses 11 features; Winger archetypes use a separately selected eight-feature clustering model.')"
    # In the v4 card the line is inside an else block; keep its indent.
    if old_note.strip() in info:
        info = info.replace('    '+old_note, "            st.caption('Archetype describes a historical cluster, not every individual metric.')\n"
                            "            if str(row.primary_position) == 'Winger':\n"
                            "                st.caption('Winger similarity uses 11 features; Winger archetypes use a separately selected eight-feature clustering model.')")
    card_text = card_text[:match.start()] + info + card_text[match.end():]
    styles = list(re.finditer(r"^    st\.markdown\('''<style>[^\n]*portrait-placeholder[^\n]*</style>''',\s*unsafe_allow_html=True\)\s*$", main_text, re.M))
    if len(styles) != 1:
        raise ValueError('Expected original style not found; no files changed.')
    m = styles[0]
    main_text = main_text[:m.start()] + "    st.markdown('''" + STYLE + "''', unsafe_allow_html=True)\n" + main_text[m.end():].lstrip('\n')
    for node, replacement in sorted([(card, card_text), (main, main_text)], key=lambda p: p[0].lineno, reverse=True):
        lines[node.lineno-1:node.end_lineno] = replacement.splitlines(keepends=True)
    result = ''.join(lines)
    # Only remove the unused UI import, never the signed support module itself.
    result, count = re.subn(r'\bportrait_for,\s*', '', result, count=1)
    if count != 1:
        raise ValueError('Expected portrait import not found; no files changed.')
    ast.parse(result)
    return result


def install(root):
    root = Path(root)
    updates = []
    for name in ('streamlit_app_v4.py', 'streamlit_app.py'):
        path = root / name
        if not path.exists() and name == 'streamlit_app.py':
            continue
        data = path.read_bytes()
        text = data.decode('utf-8-sig').replace('\r\n', '\n')
        updated = patch_source(text)
        if updated != text:
            if b'\r\n' in data:
                updated = updated.replace('\n', '\r\n')
            updates.append((path, data, updated.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8')))
    if not updates:
        print('UI polish already installed; no changes.')
        return None
    backup = Path(tempfile.mkdtemp(prefix='scoutiq_ui_backup_'))
    for path, data, _ in updates:
        (backup / path.name).write_bytes(data)
    replaced = []
    try:
        for path, data, encoded in updates:
            tmp = path.with_suffix('.py.ui-tmp')
            try:
                tmp.write_bytes(encoded)
                tmp.replace(path)
                replaced.append((path, data))
            finally:
                if tmp.exists(): tmp.unlink()
    except Exception:
        for path, data in replaced:
            path.write_bytes(data)
        raise
    print('UI polish installed. Original application backup:', backup)
    return backup

if __name__ == '__main__':
    install(Path(__file__).resolve().parents[1])
