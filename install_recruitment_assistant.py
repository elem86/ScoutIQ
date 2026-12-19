"""Guarded, idempotent installer for ScoutIQ v4 after Shadow Squads."""
from pathlib import Path
import ast

HOOKS=(
 ('from src.scoutiq_criteria_ui import recruitment_criteria_page','from src.scoutiq_criteria_ui import recruitment_criteria_page\nfrom src.scoutiq_recruitment_assistant_ui import assistant_page'),
 ("'Recruitment search','Visual analysis'", "'Recruitment search','Natural-language recruitment','Visual analysis'"),
 ("        load_raw.clear()", "        load_raw.clear()\n        st.session_state.pop('nlrecruit_results', None)"),
 ("    if page == 'Recruitment search':", "    if page == 'Natural-language recruitment':\n        assistant_page(profiles, raw, open_profile, save_profile_button)\n        return\n    if page == 'Recruitment search':"),
)

# The navigation token appears twice (menu and raw catalogue condition). Both need it.
def patch(source):
    if 'shadow_page(profiles, ROOT, picker, open_profile, save_profile_button)' not in source:
        raise ValueError('Expected the merged Shadow Squads application.')
    checks=[source.count(new)==(2 if i==1 else 1) for i,(old,new) in enumerate(HOOKS)]
    if all(checks): return source
    if any(checks) or 'Natural-language recruitment' in source or 'scoutiq_recruitment_assistant_ui' in source:
        raise ValueError('Partial or unexpected assistant installation; restore the app before retrying.')
    for i,(old,new) in enumerate(HOOKS):
        expected=2 if i==1 else 1
        if source.count(old)!=expected: raise ValueError(f'Unexpected hook count: {old}')
        source=source.replace(old,new)
    ast.parse(source)
    return source


def main():
    path=Path(__file__).resolve().parent/'streamlit_app_v4.py'
    before=path.read_bytes(); original=before.decode('utf-8').replace('\r\n','\n')
    result=patch(original)
    if result==original: print('Recruitment assistant already installed.'); return
    if b'\r\n' in before: result=result.replace('\n','\r\n')
    tmp=path.with_suffix('.assistant.tmp')
    tmp.write_bytes(result.encode('utf-8')); tmp.replace(path)
    print('Recruitment assistant installed. Restart Streamlit.')

if __name__=='__main__': main()
