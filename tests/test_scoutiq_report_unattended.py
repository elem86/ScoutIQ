"""Offline tests; the actual Windows power API and Ollama require local testing."""
import json
import sqlite3
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError, HTTPError
from src.scoutiq_report_awake import keep_awake, ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED
from src.scoutiq_report_priority import read_profiles, select_profiles, resume_selected, transient_connection_error, completion


class AwakeTests(unittest.TestCase):
    def test_default_and_display(self):
        for display in (False, True):
            setter=Mock(return_value=1)
            with keep_awake(platform='win32',setter=setter,display=display) as active:
                self.assertTrue(active)
                setter.assert_called_once_with(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | (ES_DISPLAY_REQUIRED if display else 0))
            self.assertEqual(setter.call_args.args,(ES_CONTINUOUS,))
    def test_interrupt_releases(self):
        setter=Mock(return_value=1)
        with self.assertRaises(KeyboardInterrupt):
            with keep_awake(platform='win32',setter=setter):
                raise KeyboardInterrupt()
        self.assertEqual(setter.call_args.args,(ES_CONTINUOUS,))
    def test_disabled_and_linux(self):
        for kw in ({'platform':'linux'},{'platform':'win32','enabled':False}):
            setter=Mock()
            with keep_awake(setter=setter,**kw) as active: self.assertFalse(active)
            setter.assert_not_called()
    def test_api_failure(self):
        setter=Mock(return_value=0)
        with keep_awake(platform='win32',setter=setter) as active: self.assertFalse(active)
        setter.assert_called_once()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:'); self.addCleanup(self.db.close)
        self.db.executescript('''CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT);
        CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT);
        CREATE TABLE llm(k TEXT,model TEXT,digest TEXT,status TEXT,draft TEXT,error TEXT,seconds REAL,PRIMARY KEY(k,model,digest));''')
        for i in range(1,5):
            key=['ita','2526',i,'Winger']; k=json.dumps(key)
            self.db.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(k,'Winger','sample',json.dumps(dict(key=key,minutes=1000,ml_ready=True,sample='sample')),'{}'))
        self.db.commit(); self.plan=select_profiles(read_profiles(self.db),'recruitment',4)
    def run_batch(self,fn,budget=600,selected=None):
        resume_selected(self.db,'model','digest',self.plan if selected is None else selected,budget,timeout=240,timeout_retries=1,refine_fn=fn,prompt_version='v')
    def test_transient_classification(self):
        for e in (TimeoutError(), ConnectionResetError(), URLError(TimeoutError()), URLError(ConnectionRefusedError())):
            self.assertTrue(transient_connection_error(e))
        for e in (ValueError(), RuntimeError(), HTTPError('http://localhost',500,'error',{},None)):
            self.assertFalse(transient_connection_error(e))
    @patch('src.scoutiq_report_priority.time.sleep')
    def test_retry_same_profile_then_resume(self,sleep):
        f=Mock(side_effect=[TimeoutError('timed out'),{}, {}, {}, {}]); self.run_batch(f)
        self.assertEqual(f.call_count,5); self.assertEqual(f.call_args_list[0].args[0],f.call_args_list[1].args[0]); self.assertEqual(f.call_args_list[0].args[2],240)
        sleep.assert_called_once_with(15); self.assertEqual(len(completion(self.db,'model','digest')[0]),4)
        self.run_batch(f); self.assertEqual(f.call_count,5)
    @patch('src.scoutiq_report_priority.time.sleep')
    def test_repeated_timeouts_stop(self,sleep):
        f=Mock(side_effect=TimeoutError('timed out')); self.run_batch(f)
        self.assertEqual(f.call_count,6); self.assertEqual(sleep.call_count,3); self.assertEqual(len(completion(self.db,'model','digest')[1]),3)
    @patch('src.scoutiq_report_priority.time.sleep')
    def test_permanent_errors_not_retried(self,sleep):
        f=Mock(side_effect=ValueError('invalid draft')); self.run_batch(f)
        self.assertEqual(f.call_count,3); sleep.assert_not_called()
    @patch('src.scoutiq_report_priority.time.sleep')
    def test_budget_prevents_retry(self,sleep):
        f=Mock(side_effect=TimeoutError('timed out')); self.run_batch(f,budget=10,selected=self.plan[:1]); self.assertEqual(f.call_count,1); sleep.assert_not_called()
    @patch('src.scoutiq_report_priority.time.sleep')
    def test_sleep_consumes_budget(self,sleep):
        clock=[0.0]
        def advance(_): clock[0]=100
        sleep.side_effect=advance
        f=Mock(side_effect=TimeoutError('timed out'))
        with patch('src.scoutiq_report_priority.time.monotonic',side_effect=lambda:clock[0]): self.run_batch(f,budget=40)
        self.assertEqual(f.call_count,1)
        self.assertEqual(len(completion(self.db,'model','digest')[1]),1)
    def test_interrupt_keeps_prior_success(self):
        f=Mock(side_effect=[{},KeyboardInterrupt()]);
        with self.assertRaises(KeyboardInterrupt): self.run_batch(f)
        self.assertEqual(len(completion(self.db,'model','digest')[0]),1)
        self.assertEqual(len(completion(self.db,'model','digest')[1]),0)

if __name__=='__main__': unittest.main()
