"""Resume offline AI refinement without changing the deterministic catalogue."""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.scoutiq_report_batch import source_signature,open_store,model_digest,export_review
from src.scoutiq_report_refinement import resume_refinement,PROMPT_VERSION


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',default='qwen2.5:7b')
    p.add_argument('--limit',type=int,default=500)
    p.add_argument('--budget-minutes',type=float,default=90)
    p.add_argument('--output',type=Path,default=ROOT/'data/processed/scoutiq_report_preparation')
    a=p.parse_args()
    if a.limit<1 or not 0<a.budget_minutes<=1440:
        p.error('positive limit and budget required (max 1440 minutes)')
    path=a.output/'reports_private.sqlite'
    if not path.is_file():
        p.error('Existing checkpoint not found. Run deterministic preparation first.')
    db=open_store(path,source_signature(ROOT))
    digest=None
    complete=False
    try:
        complete=bool(db.execute("SELECT v FROM meta WHERE k='complete'").fetchone())
        if not complete:
            raise ValueError('Deterministic catalogue is incomplete; finish original preparation first.')
        count=db.execute('SELECT COUNT(*) FROM reports').fetchone()[0]
        print(f'Reusing {count:,} deterministic reports; refinement {PROMPT_VERSION}.',flush=True)
        digest=model_digest(a.model)
        resume_refinement(db,a.model,digest,a.limit,a.budget_minutes*60)
    except KeyboardInterrupt:
        print('Interrupted; committed checkpoints retained.',flush=True)
    finally:
        try:
            if complete:
                export_review(db,a.output,a.model if digest else None,digest)
        finally:
            db.close()

if __name__=='__main__': main()
