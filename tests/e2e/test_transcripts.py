from __future__ import annotations

import subprocess
import sys


def test_transcript_verifier() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/verify_transcripts.py"],
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "verified T1-T4 transcripts" in result.stdout
