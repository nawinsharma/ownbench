from pathlib import Path
from typing import Annotated, Optional

import typer

from .data import load_examples
from .report import Result, seconds, summarise, write_report
from .runner import build_messages, open_cache, run_call
from .scoring import exact, fields, load_scorer, parse_expected

app = typer.Typer(add_completion=False)


@app.command()
def main(
    data: Annotated[Path, typer.Argument(exists=True, help="CSV file, or folder of inputs with .expected files.")],
    model: Annotated[list[str], typer.Option("--model", "-m", help="LiteLLM model name. Repeat for each model.")],
    prompt: Annotated[Optional[str], typer.Option(help="Prompt with {column} placeholders.")] = None,
    prompt_file: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False)] = None,
    score: Annotated[str, typer.Option(help="exact, fields, or path/to/file.py:function")] = "exact",
    out: Annotated[Path, typer.Option(help="Where to write the HTML report.")] = Path("ownbench-report.html"),
    cache: Annotated[Path, typer.Option(help="SQLite file with cached answers.")] = Path(".ownbench/cache.db"),
    max_tokens: Annotated[int, typer.Option(min=1, help="Output limit per answer, including reasoning.")] = 4096,
    fresh: Annotated[bool, typer.Option("--fresh", help="Ignore cached answers and call the models again.")] = False,
):
    """Run your own examples through several models and compare accuracy, latency and cost."""
    if (prompt is None) == (prompt_file is None):
        raise typer.BadParameter("Give either --prompt or --prompt-file.")
    template = prompt if prompt is not None else prompt_file.read_text(encoding="utf-8")

    # Check everything before the first call, because calls cost money.
    try:
        examples = load_examples(data)
        requests = [build_messages(template, example) for example in examples]
        scorer = load_scorer(score)
        for example in examples:
            if scorer is fields:
                parse_expected(example.expected)
            elif scorer is exact and not isinstance(example.expected, str):
                raise ValueError("'expected.<field>' columns need --score fields or a custom function")
    except ValueError as error:
        raise typer.BadParameter(str(error))

    db = open_cache(cache)
    results: dict[str, list[Result]] = {}
    for name in dict.fromkeys(model):
        results[name] = []
        with typer.progressbar(list(zip(examples, requests)), label=name) as progress:
            for example, messages in progress:
                call = run_call(db, name, messages, max_tokens, fresh)
                points = 0.0 if call.error else scorer(call.output, example.expected)
                results[name].append(Result(call, points))
    db.close()

    summaries = sorted((summarise(name, r) for name, r in results.items()), key=lambda s: -s.accuracy)
    width = max(len(s.model) for s in summaries)
    typer.echo(f"\n{'Model':<{width}}  {'Accuracy':<16}  {'95% range':<9}  {'Median':>8}  {'Cost/1,000':>11}")
    for s in summaries:
        errors = f"  {s.errors} errors" if s.errors else ""
        typer.echo(f"{s.model:<{width}}  {s.accuracy_text:<16}  {s.range_text:<9}  {seconds(s.latency):>8}  {s.cost_text:>11}{errors}")

    write_report(out, data.name, template, score, examples, results, summaries)
    typer.echo(f"\nReport: {out}")
