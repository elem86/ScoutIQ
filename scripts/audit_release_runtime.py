"""Read-only local release inventory for ScoutIQ v4 (no data upload or packaging).
Run from the development environment: python scripts/audit_release_runtime.py
"""
from __future__ import annotations
import argparse
import ast
from collections import deque
from importlib import metadata
import json
from pathlib import Path
import platform
import sqlite3
from contextlib import closing
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RELEASE = 'data/processed/scoutiq_ml/nine_role_release_candidate'
DATA = 'data/processed/'
CATALOGUE = DATA + 'scoutiq_report_preparation/intelligence_v21'
EXTRAS = {
    DATA+'scoutiq_ml/multi_position_features/observed_position_features.parquet': 'positional statistics',
    DATA+'scoutiq_ml/wide_position_consolidation_experiment/wing_experiment_merged_features.parquet': 'merged winger statistics',
    DATA+'scoutiq_ml/multi_position_foundation/observed_position_foundation.parquet': 'position usage',
    DATA+'openplay_v0_1_0/player_match_clean.parquet': 'player match history, team and position maps',
    DATA+'openplay_v0_1_0/matches_clean.parquet': 'match and team history',
}
PACKAGES = ('pandas','numpy','pyarrow','streamlit','plotly','reportlab','scikit-learn','joblib','scipy','pillow','requests','psycopg','pytest')


def inspect_file(root, rel, purpose):
    p = root / rel
    safe = p.resolve().is_relative_to(root.resolve())
    exists = safe and p.is_file() and not p.is_symlink()
    return {'path': rel, 'purpose': purpose, 'exists': bool(exists),
            'bytes': p.stat().st_size if exists else None,
            'status': 'present' if exists else ('unsafe path' if not safe or p.is_symlink() else 'missing')}


def import_inventory(root):
    """Conservative static traversal; function-local imports included, not a lockfile."""
    queue = deque(['streamlit_app_v4.py']); seen = set(); external = set()
    while queue:
        rel = queue.popleft()
        if rel in seen or not (root/rel).is_file(): continue
        seen.add(rel)
        tree = ast.parse((root/rel).read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import): names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
                if node.module == 'src': names = ['src.'+a.name for a in node.names]
            for name in names:
                top = name.split('.')[0]
                if top == 'src':
                    path = name.replace('.','/')+'.py'
                    if (root/path).is_file(): queue.append(path)
                elif top not in sys.stdlib_module_names and top != '__future__':
                    external.add(top)
    return {'local_modules': sorted(seen), 'external_import_roots': sorted(external)}


def git_review(root):
    try:
        head = subprocess.run(['git','rev-parse','HEAD'], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
        branch = subprocess.run(['git','branch','--show-current'], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
        tracked = subprocess.run(['git','ls-files','-z'], cwd=root, capture_output=True, check=True).stdout.decode('utf-8','replace').split('\0')
        suspicious = []
        for p in tracked:
            if not p: continue
            q = p.lower(); name = Path(q).name
            if ((q.startswith(('data/raw/','data/processed/','data/external/','data/interim/')) and name != '.gitkeep')
                    or q.startswith(('.venv','outputs/','exports/','dist/'))
                    or q.endswith(('.sqlite','.sqlite3','.db','.dump','.backup','.pkl','.pickle','.joblib','.sqlite-wal','.sqlite-shm'))
                    or (name.startswith('.env') and name != '.env.example') or q == '.streamlit/secrets.toml'):
                suspicious.append(p)
        return {'branch':branch,'commit':head,'tracked_sensitive_candidate_count':len(suspicious),
                'tracked_sensitive_candidates':suspicious,'history_audited':False}
    except (OSError, subprocess.CalledProcessError):
        return {'status':'git metadata unavailable','history_audited':False}


def audit(root, verify=True):
    # Use the actual branch constants so the allowlist cannot drift from startup checks.
    from src.scoutiq_nine_role_similarity import RELEASE_SUBDIR, RELEASE_FILES, SOURCE_FILES
    from src.scoutiq_written_reports import latest_catalogue, VERSION
    release = DATA+RELEASE_SUBDIR
    paths = {release+'/'+name:'release index / startup integrity' for name in RELEASE_FILES}
    paths[release+'/nine_role_release_artifact_fingerprints.csv']='startup integrity manifest'
    paths.update({DATA+name:'source fingerprint required by startup' for name in SOURCE_FILES})
    paths.update(EXTRAS)
    checks = {}
    catalogue = None
    try:
        catalogue = latest_catalogue(root)
        rel = catalogue.relative_to(root).as_posix()
        if not rel.startswith(CATALOGUE+'/'):
            raise ValueError('Unexpected catalogue path')
        paths[rel]='deterministic v2.1 catalogue (rights review required)'
        row = inspect_file(root, rel, paths[rel])
        if not row['exists']: raise ValueError('Catalogue path unsafe or missing')
        sidecars = [s for s in ('-wal','-shm','-journal') if Path(str(catalogue)+s).exists()]
        with closing(sqlite3.connect(catalogue.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
            conn.execute('PRAGMA query_only=ON')
            meta = dict(conn.execute('SELECT k,v FROM meta'))
            count = conn.execute('SELECT COUNT(*) FROM reports').fetchone()[0]
        checks['catalogue']={'status':'ok' if meta.get('version')==VERSION and meta.get('complete')=='1' and not sidecars else 'review',
                             'version':meta.get('version'), 'complete':meta.get('complete')=='1', 'report_count':count, 'sidecars_present':sidecars}
    except (OSError,ValueError,sqlite3.Error,RuntimeError) as exc:
        checks['catalogue']={'status':'error','error_type':type(exc).__name__}
    files = [inspect_file(root,p,purpose) for p,purpose in sorted(paths.items())]
    missing = [x['path'] for x in files if not x['exists']]
    if verify and not missing:
        try:
            from src.scoutiq_similarity import verify_fingerprints
            rel_dir = root/release
            a = verify_fingerprints(rel_dir,rel_dir/'nine_role_release_artifact_fingerprints.csv',RELEASE_FILES)
            b = verify_fingerprints(root/DATA,rel_dir/'nine_role_release_source_fingerprints.csv',SOURCE_FILES)
            checks['startup_fingerprints']={'status':'ok','release_entries':a,'source_entries':b}
        except Exception as exc:
            checks['startup_fingerprints']={'status':'error','error_type':type(exc).__name__,'detail':str(exc).replace(str(root),'<project>')[:500]}
        if catalogue is not None and checks.get('catalogue',{}).get('status')=='ok':
            try:
                from src.scoutiq_report_source_verification import signature_candidates, verified_signature
                verified_signature(catalogue,signature_candidates(root))
                checks['catalogue_source_signature']={'status':'ok'}
            except Exception as exc:
                checks['catalogue_source_signature']={'status':'error','error_type':type(exc).__name__,'detail':str(exc).replace(str(root),'<project>')[:500]}
    else:
        checks['startup_fingerprints']={'status':'skipped','reason':'missing files' if missing else 'inventory-only'}
    versions={}
    for package in PACKAGES:
        try: versions[package]=metadata.version(package)
        except metadata.PackageNotFoundError: versions[package]=None
    total=sum(x['bytes'] or 0 for x in files)
    return {'format_version':1,'scope':'ScoutIQ v4 known runtime data dependencies; no player records or secrets',
            'platform':platform.system(),'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,
            'git':git_review(root),'installed_packages':versions,'static_import_inventory':import_inventory(root),
            'files':files,'required_file_count':len(files),'missing_or_unsafe':missing,
            'total_uncompressed_bytes':total,'checks':checks,
            'redistribution_status':'NOT CLEARED: inventory is not permission to publish',
            'excluded':['personal workspace SQLite','raw data','archived AI drafts and checkpoints','exports and notes','virtual environments','credentials','old report catalogues']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory-only',action='store_true',help='Skip hashing checks; still inventory files and read catalogue metadata.')
    args=parser.parse_args()
    sys.path.insert(0,str(ROOT))
    result=audit(ROOT,verify=not args.inventory_only)
    dest=ROOT/'dist'/'scoutiq_release_inventory.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    tmp.replace(dest)
    print(f"Runtime candidates: {result['required_file_count']}")
    print(f"Missing or unsafe: {len(result['missing_or_unsafe'])}")
    print(f"Total existing size: {result['total_uncompressed_bytes']/1024**3:.3f} GiB")
    for key, value in result['checks'].items(): print(f"{key}: {value['status']}")
    print('Report: dist/scoutiq_release_inventory.json')
    print('No files packaged or uploaded; rights review still required.')
    return 1 if result['missing_or_unsafe'] or any(v['status'] in ('error','review') for v in result['checks'].values()) else 0

if __name__=='__main__':
    raise SystemExit(main())
