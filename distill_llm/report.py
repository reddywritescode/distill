from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from distill_llm.prices import savings_percent
from distill_llm.store import Store


def report_payload(store: Store) -> dict[str, Any]:
    latest_eval = store.latest_eval()
    latest_job = store.latest_job()
    status = store.status()
    payload: dict[str, Any] = {
        "status": status,
        "job": dict(latest_job) if latest_job else None,
        "eval": dict(latest_eval) if latest_eval else None,
    }
    if latest_eval:
        payload["savings_percent"] = savings_percent(
            float(latest_eval["cost_before"]), float(latest_eval["cost_after"])
        )
    else:
        payload["savings_percent"] = 0
    return payload


def write_json_report(store: Store, path: str | Path) -> Path:
    out = Path(path)
    out.write_text(json.dumps(report_payload(store), indent=2, sort_keys=True), encoding="utf-8")
    return out


def write_html_report(store: Store, path: str | Path) -> Path:
    template_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(loader=FileSystemLoader(template_dir), autoescape=select_autoescape())
    html = env.get_template("report.html.j2").render(report=report_payload(store))
    out = Path(path)
    out.write_text(html, encoding="utf-8")
    return out
