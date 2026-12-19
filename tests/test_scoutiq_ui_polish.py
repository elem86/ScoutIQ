import ast
from pathlib import Path
import tempfile
import unittest
from scripts.install_ui_polish import install, patch_source

SOURCE = '''from src.scoutiq_app_support import (age_label, portrait_for, comparison_names)

def profile_card(row):
    with st.container(border=True):
        pic, info = st.columns([1, 5])
        with pic:
            portrait = portrait_for(ROOT, row.player_id)
            st.markdown('<div class="portrait-placeholder">X</div>')
        with info:
            st.subheader(str(row.player))
            a, b = st.columns(2)
            a.metric('Minutes', f'{int(row.minutes):,}')
            b.metric('Season-start age', age_label(row))
        st.caption('Other profile content')

def recruitment(engine, profiles):
    return weighted_similarity(engine, key, cfg, weights)

def full_profile(engine, profiles):
    profile_card(q)
    written_report_panel(ROOT, q)
    profile_report_panel(engine, q)

def main():
    st.markdown(\'''<style>.portrait-placeholder{width:100px;}</style>\''',unsafe_allow_html=True)
    st.sidebar.title('ScoutIQ')
    page = st.sidebar.radio('Navigation', ['Overview','Watchlists'], key='nav')
'''

class UIPolishTests(unittest.TestCase):
    def test_portrait_removed(self):
        out=patch_source(SOURCE)
        self.assertNotIn('portrait_for',out)
        self.assertNotIn('portrait-placeholder',out)
        self.assertNotIn('pic, info',out)
        self.assertIn('        st.subheader(str(row.player))',out)
        ast.parse(out)
    def test_age_status_separate(self):
        out=patch_source(SOURCE)
        self.assertIn("age_label(row).partition(' (')",out)
        self.assertIn("b.metric('Season-start age', age)",out)
        self.assertIn("b.caption(status.rstrip(')'))",out)
    def test_preserve_other_functions(self):
        out=patch_source(SOURCE)
        a,b=map(ast.parse,(SOURCE,out))
        keep=lambda t:{n.name:ast.dump(n) for n in t.body if isinstance(n,ast.FunctionDef) and n.name not in ('main','profile_card')}
        self.assertEqual(keep(a),keep(b))
        self.assertIn("page = st.sidebar.radio('Navigation', ['Overview','Watchlists'], key='nav')",out)
    def test_idempotent(self):
        out=patch_source(SOURCE)
        self.assertEqual(out,patch_source(out))
    def test_unrecognized_layout_refused(self):
        with self.assertRaises(ValueError): patch_source(SOURCE.replace('st.columns([1, 5])','st.columns([2, 5])'))
    def test_install_preserves_crlf_backup_and_signed_modules(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); app=root/'streamlit_app_v4.py'; original=SOURCE.replace('\n','\r\n').encode(); app.write_bytes(original)
            legacy=root/'streamlit_app.py'; legacy.write_text(SOURCE)
            signed=root/'src'; signed.mkdir(); evidence=signed/'scoutiq_app_support.py'; evidence.write_bytes(b'untouched')
            backup=install(root)
            try:
                self.assertEqual((backup/app.name).read_bytes(), original)
                self.assertEqual((backup/legacy.name).read_text(), SOURCE)
                self.assertIn(b'\r\n',app.read_bytes());self.assertEqual(evidence.read_bytes(),b'untouched')
                self.assertIsNone(install(root))
            finally:
                for f in backup.iterdir():f.unlink()
                backup.rmdir()
    def test_preflight_all_files(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); app=root/'streamlit_app_v4.py'; app.write_text(SOURCE); (root/'streamlit_app.py').write_text('x=1\n')
            with self.assertRaises(ValueError):install(root)
            self.assertEqual(app.read_text(),SOURCE)

if __name__=='__main__':unittest.main()
