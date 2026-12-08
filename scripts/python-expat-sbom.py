"""Expose the Expat actually loaded by Python, including statically bundled copies.

The CPE identity follows the Python Software Foundation's release SBOM:
https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz.spdx.json
Grype supplies the vulnerability data; this script does not maintain a CVE list.
"""

import hashlib
import json
from pathlib import Path
import platform
import pyexpat
import re
import sys


EXPECTED_PATCH_SHA256 = '55350bc82eeb09b0626bda68f590ebdeafc271b064b947e7cbd40e4924df2351'


def verify_patched_expat(extension):
    evidence = json.loads(extension.with_name('cermed-expat.json').read_text())
    if evidence.get('version') != '2.11.0' or evidence.get('patch_sha256') != EXPECTED_PATCH_SHA256:
        raise ValueError('Missing reviewed Expat CVE-2026-137992 fix')
    if evidence.get('extension_sha256') != hashlib.sha256(extension.read_bytes()).hexdigest():
        raise ValueError('Expat extension and fix evidence disagree')


def main():
    version = ".".join(map(str, pyexpat.version_info))
    fix_properties = []
    if version == '2.11.0':
        verify_patched_expat(Path(pyexpat.__file__))
        fix_properties.append({
            'name': 'cermed:expat-fix-sha256', 'value': EXPECTED_PATCH_SHA256,
        })
    image_id, architecture = sys.argv[1:]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
        raise ValueError("Expected Docker image ID")
    print(json.dumps({
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {"properties": [
            {"name": "cermed:image-id", "value": image_id},
            {"name": "cermed:architecture", "value": architecture},
        ]},
        "components": [{
            "type": "library",
            "name": "expat",
            "version": version,
            "bom-ref": "python-pyexpat",
            "cpe": f"cpe:2.3:a:libexpat_project:libexpat:{version}:*:*:*:*:*:*:*",
            "properties": [
                {"name": "cermed:python-version", "value": platform.python_version()},
                {"name": "cermed:extension-path", "value": pyexpat.__file__},
            ] + fix_properties,
        }],
    }, indent=2))


if __name__ == '__main__':
    main()
