"""Refine completed ScoutIQ v2 reports without recalculating statistics or running Ollama."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.scoutiq_report_intelligence_v21_batch import run
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,help='Explicit completed v2 SQLite path; default latest v2 timestamp')
    run(ROOT,p.parse_args().source)
