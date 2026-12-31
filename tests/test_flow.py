"""End to end through the CLI and LiteLLM, against a local OpenAI-compatible server."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from typer.testing import CliRunner

from ownbench.cli import app

GOOD, BAD, BROKEN = "openai/gpt-4o-mini", "openai/unpriced-model", "openai/broken"


@pytest.fixture
def server(monkeypatch):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(body)
            model, prompt = body["model"], json.dumps(body["messages"])
            if model == "broken":
                status, reply = 400, {"error": {"message": "server says no"}}
            else:
                right = "Paris" if "France" in prompt else "Rome"
                answer = right if model == "gpt-4o-mini" else "<script>alert(1)</script>"
                status, reply = 200, {
                    "id": "x", "object": "chat.completion", "created": 0, "model": model,
                    "choices": [{"index": 0, "finish_reason": "stop",
                                 "message": {"role": "assistant", "content": answer}}],
                    "usage": {"prompt_tokens": 1000, "completion_tokens": 10, "total_tokens": 1010},
                }
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, args=[0.01], daemon=True).start()
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    monkeypatch.setenv("OPENAI_API_BASE", f"http://127.0.0.1:{httpd.server_port}")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-test-key")
    yield requests
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def bench(tmp_path, monkeypatch, server):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "d.csv").write_text("country,expected\nFrance,Paris\nItaly,Rome\n")

    def run(*extra, models=(GOOD, BAD, BROKEN)):
        args = ["d.csv", "--prompt", "Capital of {country}?", *extra]
        for model in models:
            args += ["-m", model]
        return CliRunner().invoke(app, args)

    return run


def row(output, model):
    table = output.split("Accuracy", 1)[1]
    return next(line for line in table.splitlines() if line.startswith(model))


def test_three_models_are_compared(bench, server, tmp_path):
    result = bench()
    assert result.exit_code == 0, result.output
    assert len(server) == 6  # one request per example per model, no hidden retries

    good = row(result.output, GOOD)
    assert "100.0% (2/2)" in good
    assert "$0.1560" in good  # 1000 calls x (1000 in @ $0.15/M + 10 out @ $0.60/M)
    assert "34-100%" in good
    assert "0.0% (0/2)" in row(result.output, BAD)
    assert "unknown" in row(result.output, BAD)
    assert "2 errors" in row(result.output, BROKEN)

    html = (tmp_path / "ownbench-report.html").read_text()
    assert "100.0% (2/2)" in html
    assert "34-100%" in html
    assert "Accuracy per field" not in html  # only for field scoring
    assert "<script>alert" not in html and "&lt;script&gt;alert" in html
    assert "server says no" in html


def test_report_shows_accuracy_per_field(bench, tmp_path):
    (tmp_path / "d.csv").write_text("country,expected.city\nFrance,Paris\n")
    bench("--score", "fields", models=[GOOD])
    html = (tmp_path / "ownbench-report.html").read_text()
    assert "Accuracy per field" in html
    assert "<td>city</td>" in html and "0.0% (0/1)" in html


def test_rerun_uses_cache_and_retries_only_errors(bench, server):
    bench()
    server.clear()
    result = bench()
    assert [r["model"] for r in server] == ["broken", "broken"]
    assert "100.0% (2/2)" in row(result.output, GOOD)


def test_fresh_ignores_cache(bench, server):
    bench(models=[GOOD])
    bench("--fresh", models=[GOOD])
    assert len(server) == 4


def test_changed_prompt_is_not_served_from_cache(bench, server):
    bench(models=[GOOD])
    bench("--prompt", "Name the capital: {country}", models=[GOOD])
    assert len(server) == 4


def test_key_is_never_written_to_disk(bench, tmp_path):
    bench()
    written = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert len(written) >= 3
    assert not [p for p in written if b"sk-secret-test-key" in p.read_bytes()]


def test_images_are_sent_to_the_model(bench, server, tmp_path):
    (tmp_path / "scans").mkdir()
    (tmp_path / "scans/a.png").write_bytes(b"png")
    (tmp_path / "scans/a.expected.txt").write_text("Rome")
    result = CliRunner().invoke(app, ["scans", "--prompt", "Read this", "-m", GOOD])
    assert "100.0% (1/1)" in result.output
    parts = server[0]["messages"][0]["content"]
    assert parts[1]["image_url"]["url"] == "data:image/png;base64,cG5n"


@pytest.mark.parametrize("extra", [["--prompt", "{typo}"], ["--score", "fields"], ["--score", "nope"]])
def test_bad_setup_fails_before_any_paid_call(bench, server, extra):
    result = bench(*extra)
    assert result.exit_code == 2
    assert server == []
