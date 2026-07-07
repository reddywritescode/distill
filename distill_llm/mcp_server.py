from __future__ import annotations

import json
import sys
from typing import Any

from distill_llm.pipeline import Pipeline
from distill_llm.report import report_payload


def call_tool(name: str, payload: dict[str, Any]) -> Any:
    pipeline = Pipeline(payload.get("config"))
    if name == "ingest":
        return {"output": pipeline.ingest(payload["src"], payload.get("format", "openai"))}
    if name == "curate":
        options = payload.get("options", {})
        return {"output": pipeline.curate(**options)}
    if name == "train":
        return {"output": pipeline.train(payload.get("provider", "openai"), payload.get("model"))}
    if name == "evaluate":
        output, failed = pipeline.evaluate(payload.get("against", "gpt-4o"))
        return {"output": output, "regression": failed}
    if name == "get_report":
        return report_payload(pipeline.store)
    raise ValueError(f"unknown tool: {name}")


def main() -> None:
    for line in sys.stdin:
        request = json.loads(line)
        try:
            result = call_tool(request["tool"], request.get("input", {}))
            print(json.dumps({"ok": True, "result": result}), flush=True)
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}), flush=True)


if __name__ == "__main__":
    main()
