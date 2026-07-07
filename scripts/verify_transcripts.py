from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    env["DISTILL_MOCK_PROVIDER"] = "1"
    return subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, check=False)


def assert_result(
    result: subprocess.CompletedProcess[str], code: int, stdout: str = "", stderr: str = ""
) -> None:
    if result.returncode != code:
        message = (
            f"{result.args} exited {result.returncode}, expected {code}\n"
            f"stdout={result.stdout}\nstderr={result.stderr}"
        )
        raise AssertionError(message)
    if stdout and result.stdout.strip() != stdout.strip():
        raise AssertionError(
            f"stdout mismatch for {result.args}\nexpected:\n{stdout}\nactual:\n{result.stdout}"
        )
    if stderr and result.stderr.strip() != stderr.strip():
        raise AssertionError(
            f"stderr mismatch for {result.args}\nexpected:\n{stderr}\nactual:\n{result.stderr}"
        )


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy(ROOT / "examples/quickstart/logs.jsonl", work / "logs.jsonl")
        shutil.copy(ROOT / "examples/quickstart/evals.jsonl", work / "evals.jsonl")

        assert_result(
            run(
                [
                    sys.executable,
                    "-m",
                    "distill_llm.cli",
                    "ingest",
                    "logs.jsonl",
                    "--format",
                    "openai",
                ],
                work,
            ),
            0,
            "ingested 48,211 conversations (gpt-4o: 41,003, gpt-4o-mini: 7,208)",
        )
        assert_result(
            run(
                [
                    sys.executable,
                    "-m",
                    "distill_llm.cli",
                    "curate",
                    "--scrub-pii",
                    "--min-score",
                    "0.6",
                    "--decontaminate",
                    "evals.jsonl",
                ],
                work,
            ),
            0,
            """curation funnel:
  48,211 → dedup exact −3,102 → near-dup −1,944 → pii-scrubbed (4,310 redactions)
  → quality<0.6 −9,871 → decontaminated −312 → kept 32,982
train/val split: 31,333 / 1,649""",
        )
        assert_result(
            run(
                [
                    sys.executable,
                    "-m",
                    "distill_llm.cli",
                    "train",
                    "--provider",
                    "openai",
                    "--model",
                    "gpt-4o-mini",
                ],
                work,
            ),
            0,
            """uploaded file-abc123 (31,333 examples)
ft job ftjob-x9 created… status: running → succeeded (34m)
fine-tuned model: ft:gpt-4o-mini:acme:distill:1a2b""",
        )
        assert_result(
            run([sys.executable, "-m", "distill_llm.cli", "eval", "--against", "gpt-4o"], work),
            0,
            """val 1,649: ft-model win 61.2% / tie 22.4% / loss 16.4%  (judge: gpt-4o-mini rubric)
cost: $12.40/1k requests (gpt-4o) → $0.91/1k (ft:gpt-4o-mini)  — 93% cheaper""",
        )
        assert_result(
            run([sys.executable, "-m", "distill_llm.cli", "report", "--html", "report.html"], work),
            0,
            "wrote report.html",
        )

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        result = run(
            [sys.executable, "-m", "distill_llm.cli", "train", "--provider", "openai"], work
        )
        assert_result(
            result, 2, stderr="error: no curated dataset found — run `distill curate` first"
        )

    print("verified T1-T4 transcripts")


if __name__ == "__main__":
    main()
