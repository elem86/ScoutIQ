"""Integrate PCA player maps with Streamlit v4, without overwriting other code."""
from pathlib import Path
import ast


def patch_app(text):
    import_line = 'from src.scoutiq_pca_maps_ui import pca_page'
    page_item = "'PCA player maps'"
    handler = "    if page == 'PCA player maps':\n        pca_page(engine, ROOT, open_profile, save_profile_button)\n        return\n"
    if import_line in text and handler in text and text.count(page_item) >= 2:
        ast.parse(text)
        return text
    if import_line in text or page_item in text:
        raise ValueError('Partial PCA integration detected; inspect before continuing.')
    anchor = 'from src.scoutiq_visual_ui import visual_page, extended_profile_panel'
    nav = "    page = st.sidebar.radio('Navigation',"
    route = "    if page == 'Visual analysis':\n"
    if text.count(anchor) != 1 or text.count(route) != 1:
        raise ValueError('Expected Streamlit v4 anchors missing or ambiguous.')
    lines = text.splitlines(keepends=True)
    found = [i for i,line in enumerate(lines) if line.startswith(nav)]
    if len(found) != 1 or lines[found[0]].count("'Visual analysis'") != 1:
        raise ValueError('Unexpected navigation layout; no files changed.')
    i = found[0]
    lines[i] = lines[i].replace("'Visual analysis'", "'Visual analysis', 'PCA player maps'")
    result = ''.join(lines).replace(anchor,anchor+'\n'+import_line,1).replace(route,handler+route,1)
    ast.parse(result)
    return result


def main():
    root = Path(__file__).resolve().parent
    app = root / 'streamlit_app_v4.py'
    for file in ('src/scoutiq_pca_maps.py','src/scoutiq_pca_maps_ui.py'):
        if not (root/file).is_file(): raise SystemExit('Extract the full package into your ScoutIQ root first.')
    if not app.is_file(): raise SystemExit('streamlit_app_v4.py not found in this directory.')
    text = app.read_text(encoding='utf-8')
    updated = patch_app(text)
    if text == updated:
        print('PCA player maps already integrated. No changes made.'); return
    app.write_text(updated,encoding='utf-8')
    print('PCA player maps added to Streamlit v4. Existing pages preserved. Run regression tests next.')

if __name__ == '__main__':
    main()
