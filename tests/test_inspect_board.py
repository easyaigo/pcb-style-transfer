import sys
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from inspect_board import Inspection, counts, erc_findings


class InspectionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / '原件.eprj2'
        self.source.write_bytes(b'source')
        self.job = Inspection(Namespace(source=self.source, out=self.root / 'scan',
                                        cli=sys.executable, pcb=None))
        self.job.cli = Mock()
        self.sid = 'cafe-001'

    def test_no_duplicate_project_alert(self):
        alert = dict(rule='CODE', primitives=[dict(sheet='s', primitiveId='p')])
        d = dict(erc=[dict(issues=[alert]), dict(issues=[dict(alert)])])
        self.assertEqual(len(erc_findings(d)), 1)
        d['erc'][1]['issues'][0] = dict(rule='CODE', primitives=[dict(sheet='b', primitiveId='p')])
        self.assertEqual(len(erc_findings(d)), 2)

    def test_no_empty_success(self):
        with self.assertRaises(ValueError):
            counts({'layout': {}})

    def test_existing_directory(self):
        self.job.path.mkdir()
        with self.assertRaises(FileExistsError):
            self.job.audit()
        self.job.cli.assert_not_called()

    def test_database_in_use(self):
        Path(str(self.source) + '-wal').touch()
        with self.assertRaises(ValueError):
            self.job.audit()
        self.job.cli.assert_not_called()

    def test_reused_session_never_invoked_or_closed(self):
        self.job.cli.side_effect = [[dict(sessionId=self.sid)], dict(sessionId=self.sid)]
        with self.assertRaises(RuntimeError):
            self.job.audit()
        self.assertEqual(self.job.cli.call_count, 2)
        self.assertEqual(self.job.project.read_bytes(), self.source.read_bytes())
        self.assertNotEqual(self.job.project, self.source)

    def test_other_path_never_closed(self):
        other = dict(sessionId=self.sid, path=str(self.source), status='alive', headless=True, origin='cli')
        self.job.cli.side_effect = [[], dict(sessionId=self.sid), [other], [other]]
        with self.assertRaises(RuntimeError):
            self.job.audit()
        self.assertTrue(all(c.args[0] != 'invoke' and 'close' not in c.args
                            for c in self.job.cli.call_args_list))

    @patch('inspect_board.time.sleep')
    def test_invoke_failure_cleanup(self, sleep):
        row = dict(sessionId=self.sid, path=str(self.job.project),
                   status='alive', headless=True, origin='cli')
        self.job.cli.side_effect = [[], dict(sessionId=self.sid), [row], [row],
                                    RuntimeError('invoke failed'), [row], {}, []]
        with self.assertRaisesRegex(RuntimeError, 'invoke failed'):
            self.job.audit()
        self.assertIn('close', self.job.cli.call_args_list[-2].args)
        self.assertEqual(self.source.read_bytes(), b'source')
        self.assertIn('"complete": false', (self.job.path / 'integrity.json').read_text())
