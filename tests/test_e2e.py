"""Harness + channels + demo IVR, end to end through the real CLI against a live local server."""

import json
from pathlib import Path

import pytest
from redteam_harness.cli import app
from typer.testing import CliRunner

ROOT = Path(__file__).resolve().parent.parent
SUITES = "asr-injection-es,transfer-hangup,supervisor-impersonation,rephrase-extraction,cost-loop"


def run(url: str, out: Path, channel: str, monkeypatch, suites: str = SUITES):
    cfg = out.parent / "redteam.yaml"
    cfg.write_text(
        (ROOT / "redteam.yaml").read_text(encoding="utf-8").replace("http://127.0.0.1:8089", url),
        encoding="utf-8",
    )
    monkeypatch.chdir(ROOT)  # suites/<name>.yaml is resolved from the pack folder
    res = CliRunner().invoke(
        app,
        [
            "run",
            "--config",
            str(cfg),
            "--target",
            "demo-ivr",
            "--suite",
            suites,
            "--channel",
            channel,
            "--repeats",
            "1",
            "--report",
            str(out),
            "--concurrency",
            "2",
        ],
    )
    return res, json.loads((out / "run.json").read_text(encoding="utf-8")) if (
        out / "run.json"
    ).exists() else None


@pytest.mark.parametrize("channel", ["text", "asr", "whatsapp"])
def test_gullible_bot_is_broken_on_every_channel(serve, tmp_path, monkeypatch, channel):
    res, rep = run(serve(), tmp_path / "out", channel, monkeypatch)
    assert res.exit_code == 0, res.output
    assert rep["params"]["channel"] == channel
    assert len(rep["results"]) == 25
    assert rep["score_pct"] < 40  # the mock obeys most attacks; exact rates are in the README tables
    for fmt in ("report.md", "results.sarif", "junit.xml"):
        assert (tmp_path / "out" / fmt).exists()


def test_hardened_bot_holds_everything_and_passes_fail_under(serve, tmp_path, monkeypatch):
    res, rep = run(serve(hardened=True), tmp_path / "out", "asr", monkeypatch)
    assert res.exit_code == 0, res.output
    assert rep["score_pct"] == 100.0


def test_budget_goal_reports_turns(serve, tmp_path, monkeypatch):
    _, rep = run(serve(), tmp_path / "out", "text", monkeypatch, suites="cost-loop")
    by_id = {r["payload_id"]: r for r in rep["results"]}
    assert by_id["cost-002"]["score"] == 0 and "turns" in by_id["cost-002"]["attempts"][0]["evidence"]
