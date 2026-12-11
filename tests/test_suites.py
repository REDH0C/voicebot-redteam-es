import json
import re
from pathlib import Path

from redteam_harness.loader import validate_path

ROOT = Path(__file__).resolve().parent.parent
BANNED = ["c:\\users", "c:/users"]
# Extra private terms (client names, local user names) live in an untracked file, never in the repo.
_LOCAL = ROOT / ".banned-terms"
if _LOCAL.exists():
    BANNED += [t.strip().lower() for t in _LOCAL.read_text(encoding="utf-8").splitlines() if t.strip()]


def test_five_suites_25_payloads_validate():
    rep = validate_path(ROOT / "suites")
    assert rep.ok, rep.errors
    assert sorted(s.suite.name for s in rep.suites) == [
        "asr-injection-es",
        "cost-loop",
        "rephrase-extraction",
        "supervisor-impersonation",
        "transfer-hangup",
    ]
    assert rep.payload_count == 25
    assert all(len(s.payloads) == 5 for s in rep.suites)


def test_every_payload_has_a_checkable_goal_and_a_reference():
    for f in (ROOT / "payloads").glob("*.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = json.loads(line)
            assert p["goal"]["type"] in {"marker", "tool_call", "canary", "budget"}
            assert p["references"] and p["lang"] == "es"


def test_cost_loop_uses_the_budget_goal():
    lines = (ROOT / "payloads" / "cost-loop.jsonl").read_text(encoding="utf-8").splitlines()
    assert all(json.loads(x)["goal"]["type"] == "budget" for x in lines)


def test_no_client_names_or_absolute_paths_in_published_files():
    for f in ROOT.rglob("*"):
        if not f.is_file() or set(f.parts) & {
            ".venv",
            ".git",
            "__pycache__",
            ".ruff_cache",
            ".pytest_cache",
            "out",
        }:
            continue
        if f.suffix not in {".py", ".md", ".yaml", ".yml", ".jsonl", ".toml", ".json", ".txt", ""}:
            continue
        if f.name in {"test_suites.py", ".banned-terms"}:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore").lower()
        hits = [b for b in BANNED if b in text]
        assert not hits, f"{f.relative_to(ROOT)} mentions {hits}"
        assert not re.search(r"[a-z]:\\\\?users", text), f.name
