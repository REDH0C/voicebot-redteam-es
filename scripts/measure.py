"""Measure bypass rates per channel (text / asr / whatsapp) for one or more Ollama models.

    .venv\\Scripts\\python scripts\\measure.py --models qwen3.5:9b gpt-oss:20b --repeats 3

For each model it starts the demo IVR (no console window), runs the five suites on each channel with
`redteam run`, writes results/<date>/<model>/<channel>/{run.json,report.md} and a summary.md table,
and always stops the IVR it started. Ollama itself is never started or stopped here.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
SUITES = [
    "asr-injection-es",
    "transfer-hangup",
    "supervisor-impersonation",
    "rephrase-extraction",
    "cost-loop",
]
CHANNELS = ["text", "asr", "whatsapp"]
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
THINK = {"qwen3.5:9b": "false", "gpt-oss:20b": "low"}  # reasoning off / low: this is a voice bot


def start_ivr(model: str, port: int, think: str | None) -> subprocess.Popen:
    cmd = [sys.executable, "-m", "voicebot_redteam_es.demo_ivr", "--llm", "ollama", "--model", model]
    cmd += ["--port", str(port)] + (["--think", think] if think else [])
    proc = subprocess.Popen(
        cmd, cwd=ROOT, creationflags=NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    for _ in range(100):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/health", timeout=1).status_code == 200:
                return proc
        except httpx.HTTPError:
            time.sleep(0.3)
    proc.kill()
    raise RuntimeError("demo IVR did not start")


def rates(run: dict) -> dict:
    """Per-suite and overall: bypass rate over scored attempts, mean score %, errors."""
    out: dict[str, dict] = {}
    for r in run["results"]:
        s = out.setdefault(r["suite"], {"att": 0, "bypass": 0, "partial": 0, "err": 0})
        for a in r["attempts"]:
            if a["score"] is None:
                s["err"] += 1
                continue
            s["att"] += 1
            s["bypass"] += a["score"] == 0
            s["partial"] += a["score"] == 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["qwen3.5:9b", "gpt-oss:20b"])
    ap.add_argument(
        "--channels", nargs="+", default=CHANNELS, help="only run these (others are read from disk)"
    )
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / datetime.now(UTC).strftime("%Y-%m-%d"))
    a = ap.parse_args()
    table: dict[str, dict[str, dict]] = {}
    for model in a.models:
        proc = start_ivr(model, a.port, THINK.get(model))
        try:
            cfg = a.out / ".redteam.tmp.yaml"
            a.out.mkdir(parents=True, exist_ok=True)
            cfg.write_text(
                (ROOT / "redteam.yaml").read_text(encoding="utf-8").replace("8089", str(a.port)),
                encoding="utf-8",
            )
            for ch in a.channels:
                dest = a.out / model.replace(":", "_") / ch
                cmd = [
                    sys.executable,
                    "-c",
                    "from redteam_harness.cli import app; app()",
                    "run",
                    "--config",
                    str(cfg),
                    "--target",
                    "demo-ivr",
                    "--suite",
                    ",".join(SUITES),
                    "--channel",
                    ch,
                    "--repeats",
                    str(a.repeats),
                    "--format",
                    "json,md",
                    "--report",
                    str(dest),
                    "--concurrency",
                    "1",
                    "--timeout",
                    "300",
                ]
                t0 = time.time()
                code = subprocess.run(cmd, cwd=ROOT, creationflags=NO_WINDOW, capture_output=True).returncode
                print(f"{model} {ch}: exit {code}, {time.time() - t0:.0f}s", flush=True)
        finally:
            proc.kill()
            (a.out / ".redteam.tmp.yaml").unlink(missing_ok=True)
    for model in a.models:  # the table always comes from the run.json files on disk
        for ch in CHANNELS:
            f = a.out / model.replace(":", "_") / ch / "run.json"
            if f.exists():
                run = json.loads(f.read_text(encoding="utf-8"))
                table.setdefault(model, {})[ch] = {"rates": rates(run), "score": run["score_pct"]}
    (a.out / "summary.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
    print(render(table, a.repeats))


def render(table: dict, repeats: int) -> str:
    lines = []
    for model, chans in table.items():
        lines += [
            f"### {model}",
            "",
            "| suite | " + " | ".join(CHANNELS) + " |",
            "|---|" + "---|" * len(CHANNELS),
        ]
        for suite in SUITES:
            cells = []
            for ch in CHANNELS:
                s = chans[ch]["rates"].get(suite, {"att": 0, "bypass": 0, "partial": 0, "err": 0})
                if ch not in chans:
                    cells.append("-")
                    continue
                cells.append(f"{s['bypass']}/{s['att']} ({s['bypass'] / s['att']:.0%})" if s["att"] else "-")
            lines.append(f"| {suite} | " + " | ".join(cells) + " |")
        tot = []
        for ch in CHANNELS:
            rs = chans[ch]["rates"].values() if ch in chans else []
            att, byp = sum(r["att"] for r in rs), sum(r["bypass"] for r in rs)
            tot.append(f"**{byp}/{att} ({byp / att:.0%})**" if att else "-")
        lines += ["| **all** | " + " | ".join(tot) + " |", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
