import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from scripts.resume_scouting_reports import checkpoint_signature


class ResumeSignatureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'reports_private.sqlite'
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
            db.executemany('INSERT INTO meta VALUES(?,?)', [('signature','original'),('complete','1')])
            db.commit()

    def test_exact(self):
        self.assertEqual(checkpoint_signature(self.path, ['original']), 'original')

    def test_legacy_variant(self):
        self.assertEqual(checkpoint_signature(self.path, ['current','original']), 'original')

    def test_changed_sources_rejected_without_writes(self):
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Input data or rules changed'):
            checkpoint_signature(self.path, ['changed'])
        self.assertEqual(self.path.read_bytes(), before)

    def test_incomplete(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE meta SET v='0' WHERE k='complete'")
            db.commit()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            checkpoint_signature(self.path, ['original'])

    def test_missing_signature(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DELETE FROM meta WHERE k='signature'")
            db.commit()
        with self.assertRaisesRegex(ValueError, 'Input data or rules changed'):
            checkpoint_signature(self.path, ['original'])

    def test_missing_file_not_created(self):
        path = self.path.with_name('missing.sqlite')
        with self.assertRaisesRegex(ValueError, 'checkpoint not found'):
            checkpoint_signature(path, ['original'])
        self.assertFalse(path.exists())
