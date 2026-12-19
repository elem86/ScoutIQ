"""CLI dry run exercises the real SQLite preview with mocked external source loaders."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch
from scripts.resume_scouting_reports import main


class PriorityCLITests(unittest.TestCase):
    def test_dry_run_never_calls_ollama_or_writes(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'reports_private.sqlite'
            db=sqlite3.connect(path)
            db.executescript('''CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
                CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT);
                CREATE TABLE llm(k TEXT,model TEXT,digest TEXT,status TEXT,draft TEXT,error TEXT,seconds REAL);''')
            db.executemany('INSERT INTO meta VALUES(?,?)',[('complete','1'),('signature','signed')])
            key=['ita','2526',1,'Winger']; k=json.dumps(key)
            rec=dict(key=key,minutes=1500,sample='sample',ml_ready=True)
            db.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(k,'Winger','sample',json.dumps(rec),'{}'))
            db.commit(); db.close()
            before=path.read_bytes()
            batch=types.ModuleType('src.scoutiq_report_batch'); batch.open_store=Mock(); batch.model_digest=Mock(); batch.export_review=Mock()
            verification=types.ModuleType('src.scoutiq_report_source_verification'); verification.signature_candidates=Mock(return_value=['signed'])
            refinement=types.ModuleType('src.scoutiq_report_refinement'); refinement.PROMPT_VERSION='qualitative-v2'
            mods={m.__name__:m for m in (batch,verification,refinement)}
            out=io.StringIO()
            with patch.dict(sys.modules,mods), patch.object(sys,'argv',['resume','--output',d,'--strategy','recruitment','--limit','10000','--dry-run','--no-age-priority']), redirect_stdout(out):
                main()
            self.assertIn('planned profiles: 1',out.getvalue())
            self.assertIn('900+ minutes: 1',out.getvalue())
            self.assertEqual(before,path.read_bytes())
            batch.model_digest.assert_not_called(); batch.open_store.assert_not_called(); batch.export_review.assert_not_called()

if __name__=='__main__':unittest.main()
