"""Read-only planning for full-season player PDF exports."""
import math
from src.scoutiq_nine_role_app_support import profile_key, role_options, exact_position_record

THRESHOLDS = (1, 180, 450, 900)
UNCLASSIFIED = {'__UNMAPPED__', 'Unknown', 'Unclassified substitute'}


def season_export_plan(row, profiles, raw, usage, min_minutes=1):
    """Enumerate exact competition-season roles, retaining excluded/unknown minutes.

    Usage identifies roles even if their detailed source row is unavailable.
    No stats from another role or competition are substituted.
    """
    if min_minutes not in THRESHOLDS:
        raise ValueError('Unsupported position minutes threshold')
    if raw is None:
        raise ValueError('Full recorded-position source is unavailable')
    prefix = profile_key(row)[:3]
    found = {}
    for key in role_options(profiles, row, raw):
        if key[:3] != prefix:
            raise ValueError('Unexpected cross-season profile')
        rec = exact_position_record(raw, dict(comp=key[0], season=key[1], player_id=key[2], position_group_observed=key[3]))
        if rec is not None:
            mins = float(rec['minutes'])
            if math.isfinite(mins) and mins > 0:
                found[key[3]] = dict(key=key, role=key[3], minutes=mins,
                    status='Included' if mins >= min_minutes else 'Below minimum')
    if usage is not None:
        for u in usage.to_dict('records'):
            role, mins = str(u['Position']), float(u['Minutes'])
            if not math.isfinite(mins) or mins <= 0:
                continue
            if role in UNCLASSIFIED:
                found[role] = dict(key=None, role=role, minutes=mins, status='Unclassified — no positional assessment')
            elif role not in found:
                found[role] = dict(key=(*prefix,role), role=role, minutes=mins, status='Detailed statistics unavailable')
            elif not math.isclose(found[role]['minutes'], mins, rel_tol=0, abs_tol=1e-6):
                raise ValueError(f'Positional minutes mismatch for {role}; check local data sources')
    return sorted(found.values(), key=lambda p: (-p['minutes'], p['role']))


def require_position_assessment(row, loader):
    """A requested written section must be present and belong to this exact role.
    Fail the export with the actual reason rather than silently omit it.
    """
    from src.scoutiq_written_reports import ReportUnavailable, verify_identity
    key = profile_key(row)
    try:
        assessment = loader(row)
        if assessment is None:
            raise ReportUnavailable('No written assessment returned.')
        verify_identity(assessment, key, row['minutes'])
        return assessment
    except ReportUnavailable as exc:
        raise ReportUnavailable(f'{key[3]}: {exc} Uncheck written assessments only if you intentionally want a statistics-only PDF.') from exc
    except (OSError, ImportError, ValueError) as exc:
        raise ReportUnavailable(f'{key[3]}: unable to load written assessment ({type(exc).__name__}: {exc}). Check the catalogue and source files.') from exc
