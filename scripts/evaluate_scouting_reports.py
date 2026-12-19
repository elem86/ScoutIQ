"""Audit existing reports offline; never change the source checkpoint."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.scoutiq_report_quality import open_readonly,evaluate,score_review

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',default='qwen2.5:7b')
    p.add_argument('--digest')
    p.add_argument('--input',type=Path,default=ROOT/'data/processed/scoutiq_report_preparation/reports_private.sqlite')
    p.add_argument('--review-results',type=Path)
    a=p.parse_args()
    if a.review_results:
        print(json.dumps(score_review(a.review_results),indent=2)); return
    from src.scoutiq_report_batch import deterministic_report
    with closing(open_readonly(a.input)) as db:
        digests=[r[0] for r in db.execute('SELECT DISTINCT digest FROM llm WHERE model=? AND status=?',(a.model,'needs_review'))]
        if a.digest is None and len(digests)!=1: p.error(f'Expected one model digest; select --digest from {digests}')
        digest=a.digest or digests[0]
        if digest not in digests: p.error('Selected model/digest has no successful drafts')
        folder=a.input.resolve().parent/'quality'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        print('Checking stored evidence, deterministic reproduction and AI text (no model calls)...',flush=True)
        result=evaluate(db,a.model,digest,folder,deterministic_report)
    print(json.dumps(result,indent=2)); print(f'Local outputs: {folder}')
if __name__=='__main__': main()
