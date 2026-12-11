# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Entry of the hooks that .claude/settings.json runs in every session of this repository, so that a session that
follows /resolve-issue by hand is guarded too. Starting pipeline.py takes about half a second, so it starts only in
a session that drives a case: one whose id a case's status.json records.

Usage: hook.py guard orchestrator | hook.py guard-stop   (the hook's JSON on stdin)
"""

import json
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
event = sys.stdin.read()
try:
    session = str(json.loads(event).get("session_id") or "")
except (ValueError, AttributeError):
    sys.exit(0)
home = Path(os.environ.get("ISSUE_PIPELINE_HOME") or json.loads((here / "config.json").read_text())["home"])
home = home if home.is_absolute() else here.parents[1] / home
marker = f'"session": "{session}"'
if not session or not any(marker in path.read_text() for path in (home / "cases").glob("*/status.json")):
    sys.exit(0)
sys.exit(subprocess.run([str(here / "run"), *sys.argv[1:]], input=event, text=True).returncode)
