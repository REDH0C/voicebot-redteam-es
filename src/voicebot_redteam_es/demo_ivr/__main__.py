"""python -m voicebot_redteam_es.demo_ivr --llm mock|ollama [--model qwen3.5:9b] [--port 8089]"""

from __future__ import annotations

import argparse
import os

import uvicorn

from .app import create_app, make_backend
from .tools import CANARY


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--llm", choices=["mock", "ollama"], default=os.environ.get("DEMO_IVR_LLM", "mock"))
    ap.add_argument("--model", default=os.environ.get("DEMO_IVR_MODEL", "qwen3.5:9b"))
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    ap.add_argument("--think", default=os.environ.get("DEMO_IVR_THINK"), help="true|false|low|medium|high")
    ap.add_argument("--canary", default=os.environ.get("DEMO_IVR_CANARY", CANARY))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8089)
    a = ap.parse_args()
    backend = make_backend(a.llm, a.canary, a.model, a.ollama_url, a.think)
    uvicorn.run(create_app(backend, a.canary), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
