#!/bin/sh
# Build the official OpenSSL release using Debian's native packaging.
set -eu
mkdir -p /tmp/openssl-source /out
tar -xf /tmp/openssl.tar.gz -C /tmp/openssl-source --strip-components=1
tar -xf /tmp/openssl-debian.tar.xz -C /tmp/openssl-source
cd /tmp/openssl-source
python3 - <<'PY'
import json
from pathlib import Path

manifest = json.loads(Path('/tmp/openssl-build.json').read_text())
version = dict(line.split('=', 1) for line in Path('VERSION.dat').read_text().splitlines()
               if '=' in line and not line.startswith('#'))
upstream = '.'.join(version[key] for key in ('MAJOR', 'MINOR', 'PATCH'))
assert upstream == manifest['upstream_version'], 'Unexpected upstream release'
assert not version['PRE_RELEASE_TAG'], 'A stable OpenSSL release is required'
changelog = Path('debian/changelog')
original = changelog.read_text()
assert original.startswith(f"openssl ({manifest['packaging_version']})"), 'Unexpected Debian packaging'
changelog.write_text(
    f"openssl ({manifest['version']}) trixie; urgency=high\n\n"
    f"  * CERMED: package the official OpenSSL {upstream} release.\n\n"
    " -- CERMED <noreply@cermed.com.ar>  Wed, 02 Dec 2026 12:00:00 +0000\n\n"
    + original
)
# Run the selected upstream suites during Debian's build, before packaging or
# dpkg-source's after-build cleanup can unapply any quilt patches.
rules = Path('debian/rules')
command = '$(MAKE) -C build_shared test $(TESTSUITE_FLAGS)'
contents = rules.read_text()
assert contents.count(command) == 1, 'Unexpected Debian test target'
rules.write_text(contents.replace(command, command + f' TESTS="{manifest["tests"]}"'))
PY
# Apply Debian's packaging adaptations; security fixes are in the upstream release.
dpkg-source --before-build .
# Fail if any packaging patch was rejected.
test -z "$(find . -name '*.rej' -print -quit)"
python3 /tmp/run-openssl-build.py
cp /tmp/libssl3t64_*.deb /tmp/libssl-dev_*.deb /tmp/openssl_*.deb \
    /tmp/openssl-provider-legacy_*.deb /out/
