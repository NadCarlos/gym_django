"""Exercise the final-image glibc guard without pulling or running images."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "scripts/check-image-exceptions.sh"


@unittest.skipUnless(shutil.which("dpkg"), "requires Debian version comparison")
class ImagePackageVersionTests(unittest.TestCase):
    def test_final_images_require_security_updated_glibc(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            container_bin = root / "container"
            container_bin.mkdir()
            (container_bin / "dpkg").symlink_to(shutil.which("dpkg"))
            self.write_executable(container_bin / "dpkg-query", """#!/bin/sh
if [ "$IMAGE" = "$STALE_IMAGE" ] && [ "$3" = "$STALE_PACKAGE" ]; then
    echo '2.41-12+deb13u5'
    exit
fi
case "$3" in
  libc6|libc-bin|libc-l10n|locales) echo "$GLIBC_VERSION" ;;
  libsqlite3-0) echo '3.54.1-2' ;;
  libssl3t64|openssl|openssl-provider-legacy) echo '3.5.10-1~deb13u1' ;;
  *) exit 1 ;;
esac
""")
            # Execute the actual package-check payload; other probes are covered
            # by CI against real images.
            self.write_executable(root / "docker", """#!/bin/sh
case "${10}" in
  *libsqlite3-0*)
    export IMAGE="$8" PATH="$CONTAINER_BIN"
    shift 8
    exec /bin/sh "$@"
    ;;
esac
""")
            environment = {
                **os.environ,
                "PATH": f"{root}{os.pathsep}{os.environ['PATH']}",
                "CONTAINER_BIN": str(container_bin),
                "GLIBC_VERSION": "2.41-12+deb13u6",
                "STALE_IMAGE": "",
                "STALE_PACKAGE": "",
            }

            def run(**overrides):
                return subprocess.run(
                    ["bash", str(CHECK), "web", "nginx"], cwd=ROOT,
                    env={**environment, **overrides}, capture_output=True, text=True,
                )

            for version in ("2.41-12+deb13u6", "2.41-12+deb13u7"):
                result = run(GLIBC_VERSION=version)
                self.assertEqual(result.returncode, 0, result.stderr)

            for image, packages in (
                ("web", ("libc6", "libc-bin", "libc-l10n", "locales")),
                ("nginx", ("libc6", "libc-bin")),
            ):
                for package in packages:
                    with self.subTest(image=image, package=package):
                        result = run(STALE_IMAGE=image, STALE_PACKAGE=package)
                        self.assertEqual(result.returncode, 1)
                        self.assertIn(
                            f"{image}: {package} 2.41-12+deb13u5 requires",
                            result.stderr,
                        )

    @staticmethod
    def write_executable(path, content):
        path.write_text(content)
        path.chmod(0o755)
