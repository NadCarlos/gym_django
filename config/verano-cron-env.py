"""Store the container environment privately for Verano's own cron jobs."""

import os
import re
import shlex


descriptor = os.open(
    "/run/cermed-verano.env", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600
)
with os.fdopen(descriptor, "w") as output:
    for name, value in os.environ.items():
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            output.write(f"export {name}={shlex.quote(value)}\n")
