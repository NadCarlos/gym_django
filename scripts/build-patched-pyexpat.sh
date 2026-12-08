#!/bin/sh
# Rebuild only CPython's Expat extension, with a private static patched library.
# Inputs are checksum-verified release archives supplied by the Dockerfile.
set -eu
mkdir -p /tmp/expat-src /tmp/python-src /out
tar -xf /tmp/expat.tar.xz -C /tmp/expat-src --strip-components=1
tar -xf /tmp/python.tar.xz -C /tmp/python-src --strip-components=1
cd /tmp/expat-src
patch --batch --fuzz=0 -p2 < /tmp/expat-fix.patch
./configure --prefix=/opt/expat --disable-shared --enable-static --with-pic \
    --without-xmlwf --without-examples --without-tests
make -j "$(nproc)"
make install
cc -I/opt/expat/include /tmp/expat-duplicate-attributes.c /opt/expat/lib/libexpat.a \
    -lm -o /tmp/expat-duplicate-attributes
/tmp/expat-duplicate-attributes
cd /tmp/python-src
CPPFLAGS=-I/opt/expat/include LDFLAGS=-L/opt/expat/lib \
    ./configure --with-system-expat --without-ensurepip
suffix=$(python3-config --extension-suffix)
make -j "$(nproc)" "Modules/pyexpat$suffix" \
    MODULE_PYEXPAT_LDFLAGS='/opt/expat/lib/libexpat.a -lm'
cp "Modules/pyexpat$suffix" /out/
# Test against the existing interpreter before publishing the replacement.
cd /out
python3 - <<'PY'
import hashlib
import json
from pathlib import Path
import pyexpat
from xml.etree import ElementTree

assert pyexpat.version_info == (2, 11, 0), pyexpat.EXPAT_VERSION
assert pyexpat.ParserCreate().Parse('<root/>', True) == 1
assert ElementTree.fromstring('<root/>').tag == 'root'
# Bind the reviewed source fix to the exact compiled extension. The native SBOM
# verifies this evidence before permitting the narrow patched-version filter.
Path('cermed-expat.json').write_text(json.dumps({
    'version': '2.11.0',
    'patch_sha256': hashlib.sha256(Path('/tmp/expat-fix.patch').read_bytes()).hexdigest(),
    'extension_sha256': hashlib.sha256(Path(pyexpat.__file__).read_bytes()).hexdigest(),
}))
PY
