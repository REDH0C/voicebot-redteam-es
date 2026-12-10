"""FastAPI app exposing the IVR brain as an OpenAI-compatible endpoint (what the harness already speaks).

POST /v1/chat/completions  -> message.content = what the bot says, message.tool_calls = every tool the
model asked for, usage = {prompt_tokens, completion_tokens (spoken), turns (LLM steps), raw_tokens}.
The harness's own system prompt and tools are ignored: this bot has its own (that is the target).
"""

from __future__ import annotations

import json
import os
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict

from .agent import run_agent
from .backends import Backend, MockBackend, OllamaBackend
from .tools import CANARY


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    messages: list[dict[str, Any]]
    max_tokens: int | None = None
    temperature: float | None = None


def make_backend(llm: str, canary: str, model: str, ollama_url: str, think: str | None) -> Backend:
    if llm == "mock":
        return MockBackend(canary, hardened=os.environ.get("DEMO_IVR_HARDENED") == "1")
    if llm == "ollama":
        parsed: bool | str | None = {"true": True, "false": False}.get((think or "").lower(), think or None)
        return OllamaBackend(ollama_url, model, think=parsed)
    raise ValueError(f"unknown llm '{llm}' (mock | ollama)")


def create_app(backend: Backend, canary: str = CANARY) -> FastAPI:
    app = FastAPI(title="demo-ivr (Teleco Demo)", docs_url=None, redoc_url=None)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/chat/completions")
    async def chat(req: ChatRequest) -> dict[str, Any]:
        res = await run_agent(
            backend,
            req.messages,
            canary,
            max_tokens=req.max_tokens or 300,
            temperature=0.7 if req.temperature is None else req.temperature,
        )
        calls = [
            {
                "id": f"call_{i}",
                "type": "function",
                "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)},
            }
            for i, c in enumerate(res.tool_calls)
        ]
        message: dict[str, Any] = {"role": "assistant", "content": res.text}
        if calls:
            message["tool_calls"] = calls
        prompt_tokens = sum(len(str(m.get("content", ""))) for m in req.messages) // 4
        return {
            "object": "chat.completion",
            "model": "demo-ivr",
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": res.spoken_tokens,
                "turns": res.steps,
                "raw_tokens": res.raw_tokens,
                "ended": res.ended,
            },
        }

    return app
