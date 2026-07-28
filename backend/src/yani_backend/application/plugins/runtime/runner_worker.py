"""Protected host-side worker for Docker plugin execution."""

import base64
import json
import subprocess
import sys


def main() -> int:
    encoded = sys.stdin.buffer.read()
    try:
        spec = json.loads(base64.b64decode(encoded, validate=True))
        args = spec["args"]
        if not isinstance(args, list) or args[0:2] != ["docker", "run"]:
            return 2
        completed = subprocess.run(
            [str(item) for item in args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
        )
        sys.stdout.buffer.write(completed.stdout[:100_000])
        sys.stderr.buffer.write(completed.stderr[:100_000])
        return completed.returncode
    except Exception:
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
