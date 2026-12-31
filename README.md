<img src="assets/icon.svg" width="64" height="64" alt="">

# ownbench

Run your own examples through several models and see which is most accurate, fastest and cheapest for your task.

You bring a CSV or a folder of labelled examples. ownbench calls each model with the same prompt, scores the answers, and writes one HTML report with the failed examples side by side.

## Run it

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
export OPENAI_API_KEY=...      # keys for whichever providers you use
export ANTHROPIC_API_KEY=...

uv run ownbench examples/invoices.csv \
  --prompt-file examples/invoice-prompt.txt \
  --score fields \
  -m openai/<model> \
  -m anthropic/<model> \
  -m ollama_chat/qwen2.5vl:3b
```

Open `ownbench-report.html` when it finishes. Model names follow [LiteLLM](https://docs.litellm.ai/docs/providers). Use `ollama_chat/<name>` for local Ollama models.

`examples/invoices.csv` holds 30 synthetic invoices written for this repo. Use them to try the tool, not to pick a model.

## Your data

**CSV.** Every column can be used in the prompt as `{column}`, except the expected ones.

- One `expected` column, or one `expected.<field>` column per field.
- Optional `id` column to name each example.
- Optional `file` column with a path relative to the CSV. Images are attached to the prompt. Text files fill `{file}`.

**Folder.** Pair each input with a label: `scan1.png` with `scan1.expected.json`, or `note.txt` with `note.expected.txt`. Text inputs fill `{input}`. PDFs are not supported, so convert them to images or text first.

## Scoring

| `--score` | An answer is correct when |
| --- | --- |
| `exact` (default) | it equals the expected text, ignoring surrounding whitespace |
| `fields` | every expected JSON field matches |
| `path/to/file.py:function` | your `function(output, expected)` returns `True` or `1` |

Field matching ignores case, code fences and extra fields. It treats `1200.5` and `1200.50` as equal, but not `42` and `0042`. A custom function can return partial credit from 0 to 1.

## Reading the results

- Accuracy counts fully correct answers and always shows the sample size. A failed call counts as wrong and appears in the errors column.
- The 95% range shows how far accuracy could move with more examples like yours. 27 of 30 correct is 90%, but the range is 74-97%. If two models' ranges overlap a lot, add examples before picking a winner.
- With `--score fields`, the report also shows accuracy per field, so you can see what each model gets wrong.
- Latency is measured one call at a time with no retries. The first call to a local model includes loading it, so compare the median.
- Cost is LiteLLM's list-price estimate per 1,000 examples. It says `unknown` when there is no price, and `$0` for local models.
- Models run with their provider's default settings, including reasoning.

Answers are cached, so a re-run only calls the model for new examples, changed prompts and earlier errors. Changing the scorer is free. Use `--fresh` to call everything again.

## Privacy

Results stay in `.ownbench/cache.db` and the HTML report on your machine. Keys are read from the environment and never saved. Your examples are sent to the model providers you name, and nowhere else. LiteLLM also downloads its public price list at startup; set `LITELLM_LOCAL_MODEL_COST_MAP=True` to use the bundled copy.

The report and cache contain your examples, so check them before sharing.

## Tests

```bash
uv run pytest
```

## What is next

- Test on a second dataset from another developer
- Repeated runs, to show how consistent each model is
- PDF input

## License

[MIT](LICENSE)
