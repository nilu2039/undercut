import logging

import typer

app = typer.Typer(help="Undercut: precedent finder for stewards' decisions.", no_args_is_help=True)


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


@app.command()
def scrape(
    season: int = typer.Option(2026, help="Season year."),
    event: str | None = typer.Option(None, help="Only events whose name contains this text."),
    limit: int | None = typer.Option(None, help="Download at most this many new files."),
    dry_run: bool = typer.Option(False, "--dry-run", help="List what would be downloaded."),
    all_documents: bool = typer.Option(False, "--all", help="Also download non-decision documents."),
) -> None:
    """Download stewards' decision PDFs for a season (skips ones already in the manifest)."""
    from undercut.decisions.scraper import scrape as run

    new = run(season=season, event_filter=event, limit=limit, dry_run=dry_run, decisions_only=not all_documents)
    if not dry_run:
        typer.echo(f"downloaded {len(new)} new files")


@app.command("ingest-regs")
def ingest_regs(season: int = typer.Option(2026, help="Season year.")) -> None:
    """Parse regulation and guideline PDFs into regulation_chunks / regulation_changes."""
    from undercut.regulations.pipeline import ingest

    for name, n in ingest(season=season).items():
        typer.echo(f"{name}: {n}")


@app.command("ingest-decisions")
def ingest_decisions(season: int = typer.Option(2026, help="Season year.")) -> None:
    """Load downloaded stewards' decisions into the decisions table (safe to re-run)."""
    from undercut.decisions.pipeline import ingest

    for name, n in ingest(season=season).items():
        typer.echo(f"{name}: {n}")


@app.command("fetch-laps")
def fetch_laps(
    season: int = typer.Option(2026, help="Season year."),
    refetch: bool = typer.Option(False, "--refetch", help="Fetch races already stored again."),
) -> None:
    """Store lap-by-lap race positions from Jolpica for finished races not yet stored (run after each race)."""
    from undercut.laps import fetch_season

    for event, n in fetch_season(season, refetch).items():
        typer.echo(f"{event}: {n} laps")


@app.command("fetch-replays")
def fetch_replays(
    season: int = typer.Option(2026, help="Season year."),
    event: str | None = typer.Option(None, help="Only events whose name contains this text."),
) -> None:
    """Store OpenF1 incident replays for decisions that have none (not during a live session)."""
    from undercut.replays import fetch_season

    for name, n in fetch_season(season, event).items():
        typer.echo(f"{name}: {n}")


@app.command()
def embed(
    everything: bool = typer.Option(False, "--all", help="Re-embed every row (after changing the model)."),
) -> None:
    """Embed regulation chunks and decisions that have no embedding yet (run after ingest)."""
    from undercut.embeddings import embed_missing

    for name, n in embed_missing(everything).items():
        typer.echo(f"{name}: {n}")


@app.command()
def extract(limit: int | None = typer.Option(None, help="Extract at most this many decisions.")) -> None:
    """LLM-extract offence, penalty and outcome for decisions not yet extracted (run after ingest)."""
    from undercut.decisions.extract import extract_missing

    typer.echo(f"extracted: {extract_missing(limit)}")


@app.command()
def ask(question: str, k: int = typer.Option(12, help="Documents given to the model.")) -> None:
    """Answer a question from the FIA documents, with cited refs."""
    from undercut.answer import ask as run

    result = run(question, k)
    typer.echo(result.answer)
    typer.echo("\ncited decisions:" if result.cited_decisions else "\ncited decisions: -")
    for d in result.cited_decisions:
        typer.echo(f"  {d.ref}  {d.url or ''}")
    typer.echo(f"cited articles: {', '.join(result.cited_articles) or '-'}")


@app.command("eval-answers")
def eval_answers(
    only: list[str] | None = typer.Option(None, help="Only these question ids or types (repeatable)."),
    claims: bool = typer.Option(False, "--claims", help="Also check each answer for unsupported claims."),
) -> None:
    """Answer the golden questions; score cited docs/articles and answer points (and claims, if asked)."""
    from langchain_core.callbacks import get_usage_metadata_callback

    from undercut.answer import cost
    from undercut.config import get_settings
    from undercut.evals import mean, run_answers

    def fmt(v: float | None) -> str:
        return "   -" if v is None else f"{v:4.2f}"

    with get_usage_metadata_callback() as usage:
        scores = run_answers(set(only) if only else None, claims)
    if not scores:
        raise typer.BadParameter(f"no golden question has id or type {only}")
    typer.echo(f"{'id':<10} {'type':<17}   docs   arts points unsup")
    for s in scores:
        unsup = "-" if s.unsupported is None else len(s.unsupported)
        typer.echo(
            f"{s.id:<10} {s.type:<17} {fmt(s.doc_recall):>6} {fmt(s.article_recall):>6} {fmt(s.points):>6}"
            f" {unsup:>5}"
        )
        for p in s.missed:
            typer.echo(f"{'':<29}missed: {p}")
        for c in s.unsupported or []:
            typer.echo(f"{'':<29}{c}")
    doc, art, pts = (mean([getattr(s, f) for s in scores]) for f in ("doc_recall", "article_recall", "points"))
    typer.echo(f"\nmean cited-doc recall {fmt(doc)}  cited-article recall {fmt(art)}  answer points {fmt(pts)}")
    if claims:
        checked = [s.unsupported or [] for s in scores]
        typer.echo(
            f"unsupported claims {sum(map(len, checked))} in {sum(map(bool, checked))}/{len(scores)} answers"
        )
    settings = get_settings()
    secs = sum(s.seconds for s in scores) / len(scores)
    typer.echo(
        f"{len(scores)} questions; answer model {settings.answer_model}"
        f" (effort {settings.answer_reasoning_effort}), grader {settings.grader_model}, {secs:.1f} s/answer"
    )
    total = 0.0
    for model, u in usage.usage_metadata.items():
        dollars = cost(model, u["input_tokens"], u["output_tokens"])
        total += dollars or 0.0
        price = "price unknown" if dollars is None else f"${dollars:.2f}"
        typer.echo(f"  {model}: {u['input_tokens']:,} in + {u['output_tokens']:,} out tokens, {price}")
    typer.echo(f"  total ${total:.2f} (upper bound: cached input is cheaper; embeddings not counted)")


@app.command("eval-extraction")
def eval_extraction() -> None:
    """Score LLM extraction against evals/extraction-labels.jsonl (field by field)."""
    from undercut.evals import EXTRACTION_FIELDS, compare, run_extraction

    pairs = run_extraction()
    for label, got in pairs:
        if wrong := compare(label, got):
            diffs = ", ".join(f"{f}: {label.get(f)} -> {got.get(f)}" for f in wrong)
            typer.echo(f"{label['doc']}: {diffs}")
    typer.echo("")
    for f in EXTRACTION_FIELDS:
        right = sum(label.get(f) == got.get(f) for label, got in pairs)
        typer.echo(f"{f:<14} {right}/{len(pairs)}")
    exact = sum(not compare(label, got) for label, got in pairs)
    typer.echo(f"{'all fields':<14} {exact}/{len(pairs)}")


@app.command("eval")
def eval_retrieval(
    k: int = typer.Option(10, help="Score the top k search results."),
    mode: str = typer.Option("hybrid", help="Search mode: keyword, vector or hybrid."),
) -> None:
    """Score search against evals/golden-set.jsonl (recall@k and MRR)."""
    from undercut.evals import mean, run
    from undercut.search import MODES

    if mode not in MODES:
        raise typer.BadParameter(f"choose one of {', '.join(MODES)}", param_hint="--mode")

    def fmt(v: float | None) -> str:
        return "   -" if v is None else f"{v:4.2f}"

    scores = run(k=k, mode=mode)
    typer.echo(f"{'id':<10} {'type':<17} doc@{k:<3} art@{k:<3}   rr")
    for s in scores:
        typer.echo(f"{s.id:<10} {s.type:<17} {fmt(s.doc_recall):>6} {fmt(s.article_recall):>6} {fmt(s.rr):>6}")
    doc, art, mrr = (mean([getattr(s, f) for s in scores]) for f in ("doc_recall", "article_recall", "rr"))
    typer.echo(f"\nmean doc recall@{k} {fmt(doc)}  article recall@{k} {fmt(art)}  MRR {fmt(mrr)}")


@app.command()
def serve(reload: bool = False, port: int = 8000) -> None:
    """Run the FastAPI app."""
    import uvicorn

    uvicorn.run("undercut.server.main:app", port=port, reload=reload)


if __name__ == "__main__":
    app()
