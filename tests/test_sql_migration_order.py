import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from sql_migration_order import Issue, Report, audit_directory, main

ROOT = Path(__file__).resolve().parents[1]

class MigrationAuditTests(unittest.TestCase):
    def file(self, root, name, contents='-- fixture'):
        p = Path(root) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(contents, encoding='utf-8'); return p

    def test_valid_flyway_names_sorted_numerically(self):
        with tempfile.TemporaryDirectory() as td:
            self.file(td, 'V10__ten.sql', 'DO NOT READ')
            self.file(td, 'nested/V2__two.sql')
            self.file(td, 'V1.2__minor.sql')
            r = audit_directory(Path(td))
            self.assertEqual([m.version for m in r.migrations], ['1.2', '2', '10'])
            self.assertEqual(r.issues, [])

    def test_duplicate_numeric_version_and_trailing_zero_equivalence(self):
        with tempfile.TemporaryDirectory() as td:
            self.file(td, 'V1__first.sql'); self.file(td, 'V1.0__second.sql')
            r = audit_directory(Path(td))
            self.assertEqual([i.code for i in r.issues], ['duplicate_version'])

    def test_invalid_sql_filename(self):
        with tempfile.TemporaryDirectory() as td:
            self.file(td, 'update-users.sql')
            self.assertEqual(audit_directory(Path(td)).issues[0].code, 'invalid_name')

    def test_non_sql_files_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            self.file(td, 'README.md')
            self.assertEqual(audit_directory(Path(td)).migrations, [])
            self.assertEqual(audit_directory(Path(td)).issues, [])

    def test_case_insensitive_extension_and_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            self.file(td, 'v3__Third.SQL')
            r = audit_directory(Path(td))
            self.assertEqual((r.migrations[0].version, r.issues), ('3', []))

    def test_sql_contents_are_not_read_or_returned(self):
        with tempfile.TemporaryDirectory() as td:
            self.file(td, 'V1__safe.sql', 'SECRET SQL BODY')
            r = audit_directory(Path(td))
            self.assertNotIn('SECRET SQL BODY', json.dumps(r.__dict__, default=lambda x: x.__dict__))

    def test_files_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            p = self.file(td, 'V1__safe.sql', 'unchanged bytes')
            before = p.read_bytes(); audit_directory(Path(td)); self.assertEqual(p.read_bytes(), before)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / 'good'; bad = Path(td) / 'bad'; good.mkdir(); bad.mkdir()
            self.file(good, 'V1__init.sql'); self.file(bad, 'bad.sql')
            g = subprocess.run([sys.executable, str(ROOT / 'sql_migration_order.py'), str(good)], check=False, capture_output=True, text=True, errors='replace')
            b = subprocess.run([sys.executable, str(ROOT / 'sql_migration_order.py'), str(bad)], check=False, capture_output=True, text=True, errors='replace')
            self.assertEqual((g.returncode, b.returncode), (0, 1))

    def test_cli_escapes_surrogateescape_filenames_in_utf8_json(self):
        with tempfile.TemporaryDirectory() as td:
            report = Report([], [Issue('V1__bad\udcff雪😀.sql', 'invalid_name')])
            output = io.StringIO()
            with patch('sql_migration_order.audit_directory', return_value=report), redirect_stdout(output):
                self.assertEqual(main([td]), 1)

            output_bytes = output.getvalue().encode('utf-8')
            parsed = json.loads(output_bytes.decode('utf-8'))
            self.assertEqual(parsed['issues'][0]['file'], 'V1__bad\udcff雪😀.sql')
            self.assertIn(r'\udcff', output_bytes.decode('utf-8'))
            self.assertIn('雪😀', output_bytes.decode('utf-8'))

if __name__ == '__main__':
    unittest.main()
