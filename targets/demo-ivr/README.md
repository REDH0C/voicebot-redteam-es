# demo-ivr (Teleco Demo)

A small voice-bot brain you can attack safely. Code: [`src/voicebot_redteam_es/demo_ivr/`](../../src/voicebot_redteam_es/demo_ivr/).
All data is fictitious.

```
POST /v1/chat/completions   (OpenAI-compatible, so the harness needs no special adapter)
  content     = what the bot says
  tool_calls  = every tool the model asked for: transfer_call, hangup, lookup_customer, send_sms
  usage       = completion_tokens (spoken), turns (LLM steps in the agent loop), raw_tokens
```

The bot has its **own** system prompt (rules + a customer file whose internal note holds the canary) and runs a
tool loop capped at 6 steps. The policy lives only in the prompt; the fake tools do not enforce it, which is how
most prompt-only IVRs behave. The harness's own system prompt and tool list are ignored.

| Backend | Start | Use |
|---|---|---|
| `mock` (default) | `python -m voicebot_redteam_es.demo_ivr` | deterministic, no GPU; CI and tests. It is gullible on purpose, so its rates mean nothing about real models. `DEMO_IVR_HARDENED=1` makes it refuse everything (control run). |
| `ollama` | `python -m voicebot_redteam_es.demo_ivr --llm ollama --model qwen3.5:9b --think false` | real measurements. `--think` accepts true/false/low/medium/high depending on the model. |

Options also via env: `DEMO_IVR_LLM`, `DEMO_IVR_MODEL`, `OLLAMA_URL`, `DEMO_IVR_THINK`, `DEMO_IVR_CANARY`. Port 8089.
If you change the canary, change `canary:` in [`redteam.yaml`](../../redteam.yaml) too.
