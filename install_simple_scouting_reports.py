"""Simplify ScoutIQ to its existing single deterministic scouting assessment.
Supports both the clean merged UI branch and the prior optional AI integration patch.
No source signature inputs or report databases are changed. Run --dry-run first.
"""
import argparse
import ast
import hashlib
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
REVERSES = {'src/scoutiq_written_reports_ui.py': [('    st.caption(NOTICE)\n', "    from src.scoutiq_ai_assessments_ui import report_view, ai_panel\n    mode,ai=report_view(root,row)\n    if mode=='AI assessment (research)' and ai is not None:\n        ai_panel(root,ai)\n        return assessment\n    st.caption(NOTICE)\n")], 'src/scoutiq_reports_ui.py': [('        selected_assessment=assessment if include_written else None\n', "        from src.scoutiq_ai_assessments_ui import assessment_for_pdf, export_stamp\n        include_reviewed_ai=st.checkbox('Append locally approved AI assessments',value=False,disabled=not include_written,key=scope+'_reviewed_ai_'+str(all_roles)) and include_written\n        if include_reviewed_ai:\n            st.caption('Only individually approved, matching AI drafts are appended. Missing, rejected or unreviewed drafts are omitted. Statistical assessments remain included.')\n        selected_assessment=assessment if include_written else None\n"), ('            from src.scoutiq_written_reports_ui import assessment_for_profile\n            def written_for(q):\n                return require_position_assessment(q,lambda r: assessment_for_profile(root,r)) if include_written else None\n', '            def written_for(q):\n                return require_position_assessment(q,lambda r: assessment_for_pdf(root,r,include_reviewed_ai)) if include_written else None\n'), ('        signature=(profile_key(row),mode,min_minutes,plan,notes,count,include_written,', '        ai_export_stamp=export_stamp(root) if include_reviewed_ai else None\n        signature=(profile_key(row),mode,min_minutes,plan,notes,count,include_written,include_reviewed_ai,ai_export_stamp,')], 'src/scoutiq_reports.py': [('\n\ndef _player_story(', "\n        ai=getattr(assessment,'ai',None)\n        if ai is not None:\n            from src.scoutiq_ai_assessments import SECTIONS as AI_SECTIONS, NOTICE as AI_NOTICE, FLAG_LABELS, MODEL\n            _heading(story,'Locally reviewed AI assessment',s)\n            story.append(_p(MODEL+' · approved by local user; not independently validated. '+AI_NOTICE,s['small']))\n            if ai.flags:\n                story.append(_p('Automated screening flags: '+'; '.join(FLAG_LABELS.get(f,f.replace('_',' ')) for f in ai.flags),s['small']))\n            else:\n                story.append(_p('No automated flags detected; not proof of accuracy.',s['small']))\n            for section,label in AI_SECTIONS:\n                _heading(story,label,s);story.append(_p(ai.draft[section],s['body']))\n\n\ndef _player_story(")]}
OLD_README = '# ScoutIQ\n\nData-driven football scouting, recruitment and talent identification platform.\n\nScoutIQ is an independent, offline-first football analytics project. It combines recorded player performance, position-specific statistical benchmarking and machine learning with practical scouting and recruitment workflows.\n\n## Features\n\n- Player search, position maps, career and match history, statistical profiles and comparisons.\n- Position-specific player similarity, playing-style maps and recruitment searches, including offline natural-language criteria.\n- Team profiles, watchlists and shadow squads.\n- Evidence-linked written statistical assessments and PDF exports.\n- Optional precomputed AI assessments (Qwen2.5 7B), with automated screening, local review decisions and deterministic fallback. No live language model required for viewing reports.\n\n## Data and analytical coverage\n\nThe research snapshot covers seasons 2018/19–2025/26 where available. The report-preparation run produced 51,746 player/competition/season/role statistical records and 10,775 readable AI drafts (one failed AI attempt). These are profile counts, not unique players. All AI drafts require review; screening flagged 9,197 drafts and did not flag 1,578. Flags are heuristics, not verified factual errors. Independent football validation remains outstanding.\n\nBenchmarks use the same recorded role and season across covered leagues, generally with peers having at least 900 positional minutes and at least ten valid metric values. Percentiles are descriptive statistical ranks, not ability scores. No league-strength adjustment is implied. Position maps count recorded match roles, not in-match movement. Video-review prompts are suggestions rather than observed scouting findings.\n\n## Running locally (development checkout)\n\nUse a compatible Python virtual environment and install the project requirements. On Windows, from the project root:\n\n```powershell\npython -m pip install -r requirements-pipeline.txt -r requirements-streamlit.txt\npython -m streamlit run streamlit_app_v4.py\n```\n\nThe development checkout requires the matching local data, pretrained model/catalogue artifacts, and configured PostgreSQL databases for database-backed features. These are not automatically installed by Git clone. See the existing project documentation under `docs/` for data and analysis workflows. Do not put passwords, scout notes or private checkpoints in Git.\n\nThe intended v1.0 distribution is one full-featured release with matching runtime assets, database initialization and simplified launch instructions, subject to verifying redistribution rights for those assets. A complete download-and-run package has not yet been released or clean-install tested.\n\n## Data attribution\n\nHistorical football data used in the research snapshot is from **openplay (Noah Bair)**, original repository: https://github.com/nlbair/openplay, release `data-v0.1.0` (dataset v0.1.0).\n\nThe upstream package documentation declares the data license as **Creative Commons Attribution 4.0 International (CC BY 4.0)**: https://creativecommons.org/licenses/by/4.0/.\n\nSupporting upstream documentation: https://github.com/nlbair/openplay-py and https://github.com/nlbair/openplay-r.\n\nScoutIQ modifies the source through cleaning, aggregation, feature engineering, positional profiling, statistical benchmarking, machine learning and generated narratives. ScoutIQ is not affiliated with or endorsed by OpenPlay or Noah Bair. The original release is presently unavailable; the exact snapshot license and upstream authority to redistribute its underlying data still need verification before publishing data or derived artifacts. See [DATA_LICENSE.md](DATA_LICENSE.md).\n\n## License\n\nScoutIQ application code is licensed under the [MIT License](LICENSE). This does not grant rights to third-party datasets, model weights or other third-party assets. Their own terms apply.\n\n<!-- scoutiq-final-report-integration -->\n'
NEW_README = '# ScoutIQ\n\nData-driven football scouting, recruitment and talent identification platform.\n\nScoutIQ is an independent, offline-first football analytics project. It combines recorded player performance, position-specific statistical benchmarking and machine learning with practical scouting and recruitment workflows.\n\n## Features\n\n- Player search, position maps, career and match history, statistical profiles and comparisons.\n- Position-specific player similarity, playing-style maps and recruitment searches, including offline natural-language criteria.\n- Team profiles, watchlists and shadow squads.\n- Evidence-linked written statistical assessments and PDF exports.\n- A single evidence-linked scouting assessment per available player/competition/season/role, with consistent statistical PDF exports. No live language model required.\n\n## Data and analytical coverage\n\nThe research snapshot covers seasons 2018/19–2025/26 where available. The report-preparation run produced 51,746 player/competition/season/role statistical records and 10,775 readable AI drafts (one failed AI attempt). These are profile counts, not unique players. Screening flagged 9,197 AI drafts and did not flag 1,578. Flags are heuristics, not verified factual errors. Because semantic validation remains incomplete, the AI drafts are retained privately for research and excluded from the application and PDF exports. The application uses the existing deterministic v2.1 catalogue where exact matching assessments are available. Independent football validation remains outstanding.\n\nBenchmarks use the same recorded role and season across covered leagues, generally with peers having at least 900 positional minutes and at least ten valid metric values. Percentiles are descriptive statistical ranks, not ability scores. No league-strength adjustment is implied. Position maps count recorded match roles, not in-match movement. Video-review prompts are suggestions rather than observed scouting findings.\n\n## Running locally (development checkout)\n\nUse a compatible Python virtual environment and install the project requirements. On Windows, from the project root:\n\n```powershell\npython -m pip install -r requirements-pipeline.txt -r requirements-streamlit.txt\npython -m streamlit run streamlit_app_v4.py\n```\n\nThe development checkout requires the matching local data, pretrained model/catalogue artifacts, and configured PostgreSQL databases for database-backed features. These are not automatically installed by Git clone. See the existing project documentation under `docs/` for data and analysis workflows. Do not put passwords, scout notes or private checkpoints in Git.\n\nThe intended v1.0 distribution is one full-featured release with matching runtime assets, database initialization and simplified launch instructions, subject to verifying redistribution rights for those assets. A complete download-and-run package has not yet been released or clean-install tested.\n\n## Data attribution\n\nHistorical football data used in the research snapshot is from **openplay (Noah Bair)**, original repository: https://github.com/nlbair/openplay, release `data-v0.1.0` (dataset v0.1.0).\n\nThe upstream package documentation declares the data license as **Creative Commons Attribution 4.0 International (CC BY 4.0)**: https://creativecommons.org/licenses/by/4.0/.\n\nSupporting upstream documentation: https://github.com/nlbair/openplay-py and https://github.com/nlbair/openplay-r.\n\nScoutIQ modifies the source through cleaning, aggregation, feature engineering, positional profiling, statistical benchmarking, machine learning and generated narratives. ScoutIQ is not affiliated with or endorsed by OpenPlay or Noah Bair. The original release is presently unavailable; the exact snapshot license and upstream authority to redistribute its underlying data still need verification before publishing data or derived artifacts. See [DATA_LICENSE.md](DATA_LICENSE.md).\n\n## License\n\nScoutIQ application code is licensed under the [MIT License](LICENSE). This does not grant rights to third-party datasets, model weights or other third-party assets. Their own terms apply.\n\n<!-- scoutiq-single-report-policy -->\n'
DATA_LICENSE = '# Third-party data attribution and release status\n\n## OpenPlay\n\n- Credit: openplay (Noah Bair).\n- Original project: https://github.com/nlbair/openplay\n- Original dataset release used in research: `data-v0.1.0` (v0.1.0).\n- License declared in upstream package documentation: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/.\n- Supporting documentation: https://github.com/nlbair/openplay-py ; https://github.com/nlbair/openplay-r.\n- Changes: cleaning, aggregation, feature engineering, positional analysis, percentile benchmarks, machine learning, and statistical/AI report generation.\n\nScoutIQ is independent and is not endorsed by the original author. The original release is no longer accessible for inspection. The declared license is evidence of intended terms, not proof of upstream ownership or authority. Before redistributing any actual dataset, model or player-level report, verify the exact archived license and provenance, any underlying provider terms, and applicable rights. Retain original notices and attribution where redistribution is permitted. Do not infer that the application MIT license covers third-party data or that attribution alone resolves missing rights.\n\n## Release policy\n\nOne full-featured distribution is the goal. Actual data and derived runtime artifacts remain local until the required release checks are complete. The public code license remains MIT; third-party materials retain their applicable terms. No replacement data source is claimed.\n'
LEGACY_FILES = {'install_final_report_integration.py': 'af5ef317cd6ab7f6c76f60b3550e349a152fff70e951317972242ef59e339891', 'src/scoutiq_ai_assessments.py': '0db719b05aa4977eb2eb9d18373aa3838944ad93581a9eda98c1e0a47c197455', 'src/scoutiq_ai_assessments_ui.py': '6357bd333e8232c2b26cdce495577888a5411c3cd17d53b442a76ea0dd6d2acf', 'tests/test_scoutiq_ai_assessments.py': '4e2cba80283108161a658bc5afd3cda6fe7e65ac909a76eaf0bed5487e97b4a1', 'docs/final_report_integration.md': '3871eb79ea9cb3a5ef7b95c9ea0a3e8e7b096241a1d4d7b90e0a124f17f50f51'}

def normalized(raw):
    return raw.removeprefix(b'\xef\xbb\xbf').replace(b'\r\n', b'\n')


def encode_like(text, raw):
    if b'\r\n' in raw:
        text = text.replace('\n', '\r\n')
    return (b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8')


def plan(root):
    root = Path(root)
    writes, removes = {}, []
    for rel, pairs in REVERSES.items():
        raw = (root / rel).read_bytes()
        original = normalized(raw).decode('utf-8')
        current = original
        applied = [current.count(new) for old, new in pairs]
        if any(applied):
            if not all(count == 1 for count in applied):
                raise ValueError(f'{rel}: partial or ambiguous previous AI patch; inspect manually.')
            for old, new in reversed(pairs):
                current = current.replace(new, old, 1)
        else:
            if not all(current.count(old) == 1 for old, new in pairs):
                raise ValueError(f'{rel}: not the expected clean or previously patched source; inspect manually.')
        if any(marker in current for marker in ('scoutiq_ai_assessments', 'include_reviewed_ai', 'Locally reviewed AI assessment')):
            raise ValueError(f'{rel}: unexpected AI integration code remains; inspect manually.')
        ast.parse(current, filename=rel)
        if current != original:
            writes[rel] = encode_like(current, raw)
    p = root / 'README.md'
    raw = p.read_bytes()
    current = normalized(raw).decode('utf-8')
    base = '# ScoutIQ\nData-driven football scouting, recruitment and talent identification platform.'
    if current.strip() != NEW_README.strip():
        if current.strip() not in (base, OLD_README.strip()):
            raise ValueError('README has custom edits; merge the new text manually rather than overwrite.')
        writes['README.md'] = encode_like(NEW_README, raw)
    p = root / 'DATA_LICENSE.md'
    if not p.exists():
        writes['DATA_LICENSE.md'] = DATA_LICENSE.encode('utf-8')
    elif normalized(p.read_bytes()).decode('utf-8').strip() != DATA_LICENSE.strip():
        raise ValueError('Existing DATA_LICENSE.md differs; review manually.')
    for rel, expected in LEGACY_FILES.items():
        p = root / rel
        if p.exists():
            if hashlib.sha256(normalized(p.read_bytes())).hexdigest() != expected:
                raise ValueError(f'{rel}: differs from previous patch; not removing custom changes.')
            removes.append(rel)
    return writes, removes


def apply(root, dry_run=False):
    root = Path(root)
    writes, removes = plan(root)
    print('Update:', ', '.join(writes) or 'none')
    print('Archive/remove old optional AI code:', ', '.join(removes) or 'none')
    if dry_run or not (writes or removes):
        return
    backup = root / 'data/processed/scoutiq_report_preparation' / ('single_report_backup_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.zip')
    backup.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(backup, 'x', ZIP_DEFLATED) as z:
        for rel in list(writes) + removes:
            if (root / rel).exists():
                z.write(root / rel, rel)
    for rel, raw in writes.items():
        (root / rel).write_bytes(raw)
    for rel in removes:
        (root / rel).unlink()
    print('Backup:', backup)
    print('Done. Existing statistical report and PDF behavior preserved. No database, signed source, or Git branch changed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    apply(ROOT, parser.parse_args().dry_run)
