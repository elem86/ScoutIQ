"""Match legacy catalogue signatures without changing signed sources or stored data.
Only Python source line-ending variants are considered; data bytes are exact.
"""
import hashlib
from contextlib import closing
from pathlib import Path
from src.scoutiq_written_reports import _connect, ReportUnavailable, VERSION


def signature_paths(root):
    from src.scoutiq_report_batch import RELEASE_SUBDIR
    root = Path(root)
    data = root / 'data/processed'
    return (
        data / RELEASE_SUBDIR / 'nine_role_release_index.parquet',
        data / RELEASE_SUBDIR / 'nine_role_release_feature_registry.csv',
        data / 'scoutiq_ml/multi_position_features/observed_position_features.parquet',
        data / 'scoutiq_ml/wide_position_consolidation_experiment/wing_experiment_merged_features.parquet',
        *(root / 'src' / name for name in ('scoutiq_report_batch.py', 'scoutiq_criteria_search.py',
                                          'scoutiq_nine_role_app_support.py', 'scoutiq_app_support.py')),
    )


def signature_candidates(root):
    """Same ordered SHA256 as report-prep-1, permitting LF/CRLF source conversion.
    The original stored digest must equal one of these digests. No data normalization,
    semantic guessing, signature rewriting, or acceptance of changed Python content.
    """
    from src.scoutiq_report_batch import VERSION as SOURCE_VERSION
    paths = signature_paths(root)
    h = hashlib.sha256(SOURCE_VERSION.encode())
    for path in paths[:4]:
        h.update(path.name.encode())
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                h.update(chunk)
    variants = [h]
    for path in paths[4:]:
        raw = path.read_bytes()
        lf = raw.replace(b'\r\n', b'\n')
        crlf = lf.replace(b'\n', b'\r\n')
        contents = tuple(dict.fromkeys((raw, lf, crlf)))
        new = []
        for prefix in variants:
            for content in contents:
                digest = prefix.copy()
                digest.update(path.name.encode())
                digest.update(content)
                new.append(digest)
        variants = new
    return tuple(dict.fromkeys(h.hexdigest() for h in variants))


def verified_signature(path, candidates):
    import sqlite3
    try:
        with closing(_connect(path)) as db:
            meta = dict(db.execute('SELECT k,v FROM meta'))
    except sqlite3.Error as exc:
        raise ReportUnavailable('Unable to read the local written report catalogue.') from exc
    if meta.get('version') != VERSION or meta.get('complete') != '1':
        raise ReportUnavailable('The written report catalogue is incomplete or incompatible.')
    original = meta.get('original_signature')
    if not original or original not in candidates:
        raise ReportUnavailable('Written catalogue source signature mismatch, even after checking Windows line endings. Restore the matching source/data files; do not regenerate yet.')
    return original
