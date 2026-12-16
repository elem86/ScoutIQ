"""Validate the extracted release and exercise real read-only loaders."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def verify_manifest(root):
    path=root/'RELEASE_MANIFEST.json'
    if not path.is_file():
        print('No packaged manifest (development checkout).'); return
    manifest=json.loads(path.read_text(encoding='utf-8'))
    from pathlib import PurePosixPath
    seen=set()
    for row in manifest['files']:
        name=row['path']; p=PurePosixPath(name); f=root/name
        if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name or name in seen or not f.resolve().is_relative_to(root.resolve()):
            raise ValueError('Unsafe or duplicate manifest path.')
        seen.add(name)
        if f.stat().st_size!=row['bytes']: raise ValueError(f'Unexpected size: {name}')
        h=hashlib.sha256()
        with f.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''): h.update(block)
        if h.hexdigest()!=row['sha256']: raise ValueError(f'Checksum mismatch: {name}')
    print(f'Archive checksums: {len(seen)} files verified.')


def main():
    verify_manifest(ROOT)
    from audit_release_runtime import audit
    r=audit(ROOT,verify=True)
    for k in ('catalogue','startup_fingerprints','catalogue_source_signature'):
        if r['checks'].get(k,{}).get('status')!='ok': raise RuntimeError(f'{k}: {r["checks"].get(k)}')
    if r['missing_or_unsafe']: raise RuntimeError(f'Missing files: {r["missing_or_unsafe"]}')
    from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine
    from src.scoutiq_nine_role_app_support import load_position_raw, load_usage
    from src.scoutiq_written_reports import latest_catalogue, load_assessment
    from src.scoutiq_report_source_verification import signature_candidates, verified_signature
    from src.scoutiq_workspace import raw_workspace
    import reportlab, streamlit, plotly, pyarrow
    engine=NineRoleSimilarityEngine.from_project(ROOT)
    raw=load_position_raw(ROOT); usage=load_usage(ROOT)
    print(f'Analytical engine loaded; {len(raw):,} raw positional records, {len(usage):,} usage rows.')
    catalogue=latest_catalogue(ROOT)
    sig=verified_signature(catalogue,signature_candidates(ROOT))
    with closing(sqlite3.connect(catalogue.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
        k,e=conn.execute('SELECT k,evidence FROM reports LIMIT 1').fetchone()
    load_assessment(catalogue,json.loads(k),json.loads(e)['minutes'],sig)
    print(f'Deterministic catalogue verified: {r["checks"]["catalogue"]["report_count"]:,} reports; sample assessment loaded.')
    # Do not touch the user's real recruitment workspace during preflight.
    with tempfile.TemporaryDirectory() as d:
        with raw_workspace(Path(d)/'smoke.sqlite') as db:
            db.execute('INSERT INTO watchlists(name) VALUES (?)',('Smoke test',))
            assert db.execute('SELECT count(*) FROM watchlists').fetchone()[0]==1
    print('SQLite workspace and runtime imports: OK. No PostgreSQL or Ollama required for this check.')
    return 0

if __name__=='__main__': raise SystemExit(main())
