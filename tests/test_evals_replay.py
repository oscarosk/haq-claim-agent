"""The headline evaluation numbers, re-checked on every push from the recorded SIE responses (no key, no credits).

Each eval runs exactly as in eval/*/run.py, with HAQ_EVAL_DRY=1 so it writes nothing, and must reproduce the number the
README reports. If a change to the code moves one of them, this test fails.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXPECT = {"blind": "8/10", "blind_c": "8/10", "photos": "30/30", "wordings": "12/12"}


@pytest.mark.parametrize("name", list(EXPECT))
def test_eval_reproduces_readme_number(name, tmp_path):
    env = dict(os.environ, HAQ_EVAL_DRY="1", SIE_API_KEY="", HAQ_NO_CACHE="", HOME=str(tmp_path))
    out = subprocess.run([sys.executable, str(ROOT / "eval" / name / "run.py")], cwd=tmp_path, env=env,
                         capture_output=True, text=True, timeout=1200)
    line = next((l for l in out.stdout.splitlines() if l.startswith("EVAL ")), None)
    assert line == f"EVAL {EXPECT[name]}", out.stdout[-2000:] + out.stderr[-2000:]
