"""The native Expat filter must never cover a stock or altered extension."""
import hashlib
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    'expat_sbom', Path(__file__).resolve().parents[1] / 'python-expat-sbom.py',
)
sbom = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sbom)


class ExpatEvidenceTests(unittest.TestCase):
    def test_missing_proof_rejects_stock_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            extension = Path(directory) / 'pyexpat.so'
            extension.write_bytes(b'stock extension')
            with self.assertRaises(FileNotFoundError):
                sbom.verify_patched_expat(extension)
            # This version is covered by a scanner filter: inventory must fail
            # before emitting any SBOM if it lacks the reviewed build evidence.
            output = io.StringIO()
            with patch.object(sbom, 'pyexpat', SimpleNamespace(
                version_info=(2, 11, 0), __file__=str(extension),
            )), contextlib.redirect_stdout(output):
                with self.assertRaises(FileNotFoundError):
                    sbom.main()
            self.assertEqual(output.getvalue(), '')

    def test_evidence_binds_fix_to_exact_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            extension = Path(directory) / 'pyexpat.so'
            extension.write_bytes(b'reviewed extension')
            evidence = {
                'version': '2.11.0',
                'patch_sha256': sbom.EXPECTED_PATCH_SHA256,
                'extension_sha256': hashlib.sha256(extension.read_bytes()).hexdigest(),
            }
            marker = extension.with_name('cermed-expat.json')
            marker.write_text(json.dumps(evidence))
            sbom.verify_patched_expat(extension)
            output = io.StringIO()
            with patch.object(sbom, 'pyexpat', SimpleNamespace(
                version_info=(2, 11, 0), __file__=str(extension),
            )), patch.object(sbom.sys, 'argv', ['sbom', 'sha256:' + 'a' * 64, 'amd64']), \
                    contextlib.redirect_stdout(output):
                sbom.main()
            component = json.loads(output.getvalue())['components'][0]
            self.assertEqual(component['version'], '2.11.0')
            self.assertIn(':2.11.0:', component['cpe'])
            self.assertIn({'name': 'cermed:expat-fix-sha256',
                           'value': sbom.EXPECTED_PATCH_SHA256}, component['properties'])
            extension.write_bytes(b'changed extension')
            with self.assertRaisesRegex(ValueError, 'disagree'):
                sbom.verify_patched_expat(extension)

    def test_unreviewed_fix_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            extension = Path(directory) / 'pyexpat.so'
            extension.write_bytes(b'extension')
            extension.with_name('cermed-expat.json').write_text(json.dumps({
                'version': '2.11.0', 'patch_sha256': 'unreviewed',
                'extension_sha256': hashlib.sha256(extension.read_bytes()).hexdigest(),
            }))
            with self.assertRaisesRegex(ValueError, 'Missing reviewed'):
                sbom.verify_patched_expat(extension)
