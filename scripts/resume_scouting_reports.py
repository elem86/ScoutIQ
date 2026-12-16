"""Resume offline AI refinement with verified legacy source signatures."""
import argparse
import math
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def checkpoint_signature(path, candidates):
    """Read only; accept an exact stored digest among verified source variants."""
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError('Existing checkpoint not found. Run deterministic preparation first.')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        meta = dict(db.execute('SELECT k,v FROM meta'))
    if meta.get('complete') != '1':
        raise ValueError('Deterministic catalogue is incomplete; finish original preparation first.')
    original = meta.get('signature')
    if not original or original not in candidates:
        raise ValueError('Input data or rules changed, even after checking Windows line endings. Existing checkpoint preserved. Restore matching sources or deliberately choose a new output folder.')
    return original


def main():
    from src.scoutiq_report_batch import open_store, model_digest, export_review
    from src.scoutiq_report_source_verification import signature_candidates
    from src.scoutiq_report_refinement import PROMPT_VERSION
    from src.scoutiq_report_priority import (STRATEGIES, load_age_catalogue, read_profiles,
                                             select_profiles, print_plan, resume_selected)

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', default='qwen2.5:7b')
    p.add_argument('--strategy', choices=STRATEGIES, default='balanced')
    p.add_argument('--limit', type=int, help='Cumulative target within strategy; default balanced=500, recruitment=10000, latest/all=full scope')
    p.add_argument('--budget-minutes', type=float, default=90)
    p.add_argument('--output', type=Path, default=ROOT/'data/processed/scoutiq_report_preparation')
    p.add_argument('--request-timeout', type=float, default=240, help='Ollama request timeout in seconds (default 240)')
    p.add_argument('--timeout-retries', type=int, default=1, choices=(0,1,2), help='Bounded retries on timeout/connection failure')
    p.add_argument('--keep-display-awake', action='store_true', help='Keep Windows display awake during the run, as well as the system')
    p.add_argument('--allow-sleep', action='store_true', help='Disable the temporary Windows keep-awake request')
    p.add_argument('--dry-run', action='store_true', help='Read-only coverage preview; no Ollama connection or export')
    p.add_argument('--no-age-priority', action='store_true', help='Skip age metadata loading; no youth tier')
    a = p.parse_args()
    limit = a.limit if a.limit is not None else {'balanced':500,'recruitment':10000,'latest':None,'all':None}[a.strategy]
    if (limit is not None and limit < 1) or not 0 < a.budget_minutes <= 1440:
        p.error('positive limit and budget required (max 1440 minutes)')
    if not math.isfinite(a.request_timeout) or not 10 <= a.request_timeout <= 900:
        p.error('request timeout must be 10–900 seconds')
    if a.allow_sleep and a.keep_display_awake:
        p.error('--allow-sleep and --keep-display-awake cannot be combined')
    path = a.output/'reports_private.sqlite'
    if not path.is_file():
        p.error('Existing checkpoint not found. Run deterministic preparation first.')
    signature = checkpoint_signature(path, signature_candidates(ROOT))
    print('Checkpoint signature verified (including Windows line-ending variants).', flush=True)
    ages = None
    if a.strategy != 'balanced' and not a.no_age_priority:
        print('Loading verified catalogue for season-start age priority...', flush=True)
        ages = load_age_catalogue(ROOT)
    else:
        print('Age priority disabled for this plan.', flush=True)
    # Preview and selection are read-only, even if no model is installed.
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as preview:
        preview.execute('PRAGMA query_only=ON')
        profiles = read_profiles(preview, ages)
        selected = select_profiles(profiles, a.strategy, limit)
        print(f'Strategy: {a.strategy}; refinement: {PROMPT_VERSION}.', flush=True)
        if a.dry_run:
            print_plan(preview, profiles, selected, a.model)
            return
    from src.scoutiq_report_awake import keep_awake
    with keep_awake(display=a.keep_display_awake, enabled=not a.allow_sleep):
        digest = model_digest(a.model)
        db = open_store(path, signature)
        try:
            if db.execute("SELECT v FROM meta WHERE k='complete'").fetchone() != ('1',):
                raise ValueError('Deterministic catalogue is incomplete; finish original preparation first.')
            print_plan(db, profiles, selected, a.model, digest)
            resume_selected(db, a.model, digest, selected, a.budget_minutes*60,
                            timeout=a.request_timeout, timeout_retries=a.timeout_retries)
        except KeyboardInterrupt:
            print('Interrupted; committed checkpoints retained.', flush=True)
        finally:
            try:
                export_review(db, a.output, a.model, digest)
            finally:
                db.close()


if __name__ == '__main__':
    main()
