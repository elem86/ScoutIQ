"""Run from ScoutIQ root: python scripts/prepare_scouting_reports.py --model qwen2.5:7b"""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine
from src.scoutiq_nine_role_app_support import load_position_raw,scouting_catalog
from src.scoutiq_report_batch import (source_signature,open_store,prepare,model_digest,batch_refine,export_review)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',help='Local Ollama model name; omit for deterministic preparation only')
    p.add_argument('--limit',type=int,default=500)
    p.add_argument('--budget-minutes',type=float,default=90,help='AI generation budget per invocation; preparation and model download excluded')
    p.add_argument('--output',type=Path,default=ROOT/'data/processed/scoutiq_report_preparation')
    a=p.parse_args()
    if a.limit<1 or not 0<a.budget_minutes<=1440: p.error('positive limit and budget required (max 1440 minutes)')
    a.output.mkdir(parents=True,exist_ok=True)
    db=open_store(a.output/'reports_private.sqlite',source_signature(ROOT))
    digest=None
    try:
        if db.execute("SELECT v FROM meta WHERE k='complete'").fetchone():
            print('Resuming completed deterministic catalogue.',flush=True)
        else:
            print('Verifying existing release artifacts and loading recorded position data...',flush=True)
            engine=NineRoleSimilarityEngine.from_project(ROOT)
            raw=load_position_raw(ROOT); catalogue=scouting_catalog(engine.profiles(),raw)
            print(f'Prepared {prepare(db,raw,catalogue):,} deterministic reports.',flush=True)
        if a.model:
            digest=model_digest(a.model)
            batch_refine(db,a.model,digest,a.limit,a.budget_minutes*60)
    except KeyboardInterrupt:
        print('Interrupted; committed checkpoints retained.',flush=True)
    finally:
        if db.execute("SELECT v FROM meta WHERE k='complete'").fetchone():
            export_review(db,a.output,a.model if digest else None,digest)
        db.close()

if __name__=='__main__': main()
