"""Build a LOCAL ScoutIQ full-feature clean-install candidate, not a public upload."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]


def safe_file(root, name):
    if not isinstance(name, str) or '\\' in name or ':' in name:
        raise ValueError(f'Invalid relative path: {name!r}')
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or p.as_posix() != name:
        raise ValueError(f'Invalid relative path: {name!r}')
    f = root / name
    if not f.resolve().is_relative_to(root.resolve()) or any((root.joinpath(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)) or not f.is_file():
        raise ValueError(f'Missing or unsafe file: {name}')
    return f


def plan(root, report, allow):
    for k in ('catalogue','startup_fingerprints','catalogue_source_signature'):
        if report.get('checks',{}).get(k,{}).get('status') != 'ok':
            raise ValueError(f'Failed or missing preflight: {k}')
    if report.get('missing_or_unsafe'):
        raise ValueError('Required runtime files are missing or unsafe.')
    candidates = [r['path'] for r in report['files']]
    fixed = set(allow['data'])
    if len(candidates) != len(set(candidates)) or not fixed <= set(candidates):
        raise ValueError('Runtime inventory changed or contains duplicate entries.')
    extra = set(candidates) - fixed
    if len(extra) != 1:
        raise ValueError('Expected exactly one completed report catalogue.')
    catalogue = next(iter(extra))
    cp = PurePosixPath(catalogue)
    if cp.parts[:4] != ('data','processed','scoutiq_report_preparation','intelligence_v21') or len(cp.parts) != 6 or cp.name != 'reports_v21_private.sqlite':
        raise ValueError('Unexpected catalogue location.')
    if any(Path(str(root/catalogue)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
        raise ValueError('Catalogue has SQLite sidecars; stop writers before packaging.')
    observed = set(report['static_import_inventory']['local_modules'])
    if observed != set(allow['code']):
        raise ValueError('Runtime module list changed. Review the explicit allowlist before building.')
    names = sorted(set(allow['code']) | set(allow['support']) | set(candidates))
    for name in names:
        safe_file(root,name)
    return names


def build_archive(root, names, destination):
    root=Path(root).resolve(); destination=Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists(): raise FileExistsError(f'Archive already exists: {destination}')
    tmp = destination.with_suffix('.partial')
    if tmp.exists(): raise FileExistsError(f'Remove stale partial archive: {tmp}')
    manifest = {'scope':'Local clean-install candidate; not evidence of redistribution permission', 'created_utc':datetime.now(timezone.utc).isoformat(), 'files':[]}
    try:
        with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
            for name in names:
                source=safe_file(root,name); before=source.stat(); h=hashlib.sha256(); size=0
                with source.open('rb') as f, archive.open(name,'w',force_zip64=True) as out:
                    for block in iter(lambda:f.read(1024*1024),b''):
                        h.update(block); out.write(block); size+=len(block)
                after=source.stat()
                if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or size!=before.st_size:
                    raise RuntimeError(f'Input changed while packaging: {name}')
                manifest['files'].append({'path':name,'bytes':size,'sha256':h.hexdigest()})
            archive.writestr('RELEASE_MANIFEST.json',json.dumps(manifest,indent=2)+'\n')
        with zipfile.ZipFile(tmp) as archive:
            if set(archive.namelist()) != set(names)|{'RELEASE_MANIFEST.json'} or archive.testzip() is not None:
                raise RuntimeError('Archive validation failed.')
        tmp.rename(destination)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return destination


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--build',action='store_true',help='Write the local test ZIP. Default is preview.')
    args=ap.parse_args()
    sys.path.insert(0,str(ROOT))
    from audit_release_runtime import audit
    allow=json.loads((ROOT/'scripts/release_allowlist.json').read_text(encoding='utf-8'))
    report=audit(ROOT,verify=True)
    names=plan(ROOT,report,allow)
    size=sum((ROOT/n).stat().st_size for n in names)
    print(f'Validated {len(names)} files, including {len(report["files"])} data artifacts ({size/1e6:.1f} MB uncompressed).')
    print('No personal workspace, raw data, archived AI drafts, credentials or virtual environments included.')
    if args.build:
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        dest=build_archive(ROOT,names,ROOT/'dist'/f'ScoutIQ-v1.0-local-test-{stamp}.zip')
        print(f'Created: {dest}\nZIP size: {dest.stat().st_size/1e6:.1f} MB')
    else: print('Preview only. Run with --build to create the local test archive.')
    print('No upload performed. Redistribution status remains documented in DATA_LICENSE.md.')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
