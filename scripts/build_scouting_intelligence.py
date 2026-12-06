"""Build evidence-grounded ScoutIQ v2 reports; no Ollama required."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.scoutiq_report_intelligence_batch import run

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--review-csv',type=Path,help='Original quality review CSV (default: latest in quality folder)')
    p.add_argument('--unseen-limit',type=int,default=50)
    a=p.parse_args()
    if not 1<=a.unseen_limit<=500: p.error('unseen-limit must be 1–500')
    run(ROOT,a.review_csv,a.unseen_limit)

if __name__=='__main__': main()
