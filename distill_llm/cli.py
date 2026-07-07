from __future__ import annotations

import json
from typing import Annotated

import typer

from distill_llm.pipeline import Pipeline

app = typer.Typer(
    no_args_is_help=True, help="Turn LLM logs into fine-tuning datasets, evals, and cost reports."
)


def _pipeline(config: str | None) -> Pipeline:
    try:
        return Pipeline(config)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc


@app.command()
def init(config: Annotated[str | None, typer.Option("--config")] = None) -> None:
    typer.echo(_pipeline(config).init())


@app.command()
def status(config: Annotated[str | None, typer.Option("--config")] = None) -> None:
    data = _pipeline(config).status()
    typer.echo(json.dumps(data, indent=2, sort_keys=True))


@app.command()
def ingest(
    src: str,
    format: Annotated[str, typer.Option("--format")] = "openai",
    model: Annotated[str | None, typer.Option("--model")] = None,
    since: Annotated[str | None, typer.Option("--since")] = None,
    config: Annotated[str | None, typer.Option("--config")] = None,
) -> None:
    try:
        typer.echo(_pipeline(config).ingest(src, format, model, since))
    except Exception as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc


@app.command()
def curate(
    scrub_pii: Annotated[bool, typer.Option("--scrub-pii")] = False,
    min_score: Annotated[float, typer.Option("--min-score")] = 0.0,
    decontaminate: Annotated[str | None, typer.Option("--decontaminate")] = None,
    max_len: Annotated[int | None, typer.Option("--max-len")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    config: Annotated[str | None, typer.Option("--config")] = None,
) -> None:
    try:
        typer.echo(_pipeline(config).curate(scrub_pii, min_score, decontaminate, max_len, dry_run))
    except Exception as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc


@app.command("export")
def export_command(
    format: Annotated[str, typer.Option("--format")] = "openai",
    out: Annotated[str, typer.Option("--out")] = "exports",
    config: Annotated[str | None, typer.Option("--config")] = None,
) -> None:
    try:
        typer.echo(_pipeline(config).export(format, out))
    except Exception as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc


@app.command()
def train(
    provider: Annotated[str, typer.Option("--provider")] = "openai",
    model: Annotated[str | None, typer.Option("--model")] = None,
    base: Annotated[str | None, typer.Option("--base")] = None,
    suffix: Annotated[str | None, typer.Option("--suffix")] = None,
    config: Annotated[str | None, typer.Option("--config")] = None,
) -> None:
    try:
        typer.echo(_pipeline(config).train(provider, model, base, suffix))
    except RuntimeError as exc:
        typer.echo(f"error: {exc} — run `distill curate` first", err=True)
        raise typer.Exit(2) from exc
    except ConnectionError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(5) from exc
    except Exception as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc


@app.command("eval")
def eval_command(
    against: Annotated[str, typer.Option("--against")] = "gpt-4o",
    judge: Annotated[str, typer.Option("--judge")] = "gpt-4o-mini",
    n: Annotated[int | None, typer.Option("--n")] = None,
    fail_on_loss: Annotated[bool, typer.Option("--fail-on-loss")] = False,
    config: Annotated[str | None, typer.Option("--config")] = None,
) -> None:
    output, failed = _pipeline(config).evaluate(against, judge, n, fail_on_loss)
    typer.echo(output)
    if failed:
        raise typer.Exit(1)


@app.command()
def report(
    html: Annotated[str | None, typer.Option("--html")] = None,
    json_file: Annotated[str | None, typer.Option("--json")] = None,
    config: Annotated[str | None, typer.Option("--config")] = None,
) -> None:
    for line in _pipeline(config).report(html, json_file):
        typer.echo(line)


@app.command("purge-raw")
def purge_raw(config: Annotated[str | None, typer.Option("--config")] = None) -> None:
    typer.echo(_pipeline(config).purge_raw())


if __name__ == "__main__":
    app()
