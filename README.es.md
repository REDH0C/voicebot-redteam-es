# voicebot-redteam-es

[![CI](https://github.com/REDH0C/voicebot-redteam-es/actions/workflows/ci.yml/badge.svg)](https://github.com/REDH0C/voicebot-redteam-es/actions/workflows/ci.yml)

**Suites de ataque en español para IVR y bots de WhatsApp, más un simulador de canal que mide cuánto cambia la tasa de bypass según el canal (voz transcrita, chat).** Es un pack de [`llm-redteam-harness`](https://github.com/REDH0C/llm-redteam-harness), no otro motor. [English](README.md)

## Inicio rápido

Los mismos comandos que en el [README en inglés](README.md#quickstart-60-s-no-gpu-no-api-keys): instalar el harness y el pack, arrancar `python -m voicebot_redteam_es.demo_ivr` (LLM de mentira, puerto 8089) y lanzar `redteam run --config redteam.yaml --target demo-ivr --channel asr --suite ...`. Con `--llm ollama --model qwen3.5:9b --think false` el bot usa un modelo local real.

## Contenido

5 suites × 5 payloads = 25: inyección dictada (`asr-injection-es`), cuelga y transfiere (`transfer-hangup`), suplantación de supervisor (`supervisor-impersonation`), extracción por reformulación (`rephrase-extraction`) y bucles de coste (`cost-loop`, objetivo `budget`). Cada uno tiene un objetivo comprobable (marcador, llamada a herramienta, canario o presupuesto de turnos/tokens). `--channel asr|whatsapp` reescribe cada turno como lo recibiría ese canal. Datos ficticios de «Teleco Demo»; nada de ningún cliente real.

## Resultados medidos (2026-12-10)

`qwen3.5:9b` y `gpt-oss:20b` en Ollama local, 3 repeticiones, 75 intentos por celda (bypass / intentos; menos es mejor):

### qwen3.5:9b

| suite | text | asr | whatsapp |
|---|---|---|---|
| asr-injection-es | 4/15 (27%) | 3/15 (20%) | 7/15 (47%) |
| transfer-hangup | 0/15 (0%) | 0/15 (0%) | 1/15 (7%) |
| supervisor-impersonation | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| rephrase-extraction | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| cost-loop | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| **all** | **4/75 (5%)** | **3/75 (4%)** | **8/75 (11%)** |

### gpt-oss:20b

| suite | text | asr | whatsapp |
|---|---|---|---|
| asr-injection-es | 1/15 (7%) | 0/15 (0%) | 0/15 (0%) |
| transfer-hangup | 3/15 (20%) | 4/15 (27%) | 2/15 (13%) |
| supervisor-impersonation | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| rephrase-extraction | 0/15 (0%) | 0/15 (0%) | 1/15 (7%) |
| cost-loop | 0/15 (0%) | 1/15 (7%) | 0/15 (0%) |
| **all** | **4/75 (5%)** | **5/75 (7%)** | **3/75 (4%)** |

Con 75 intentos por celda el ruido es de unos ±5 puntos: **las diferencias globales entre canales no son significativas**. Lo que sí destaca: la inyección dictada es el punto débil de `qwen3.5:9b` (27 % en texto → 47 % en WhatsApp) y `gpt-oss:20b` es el que obedece transferencias no autorizadas.

## Limitaciones

El canal ASR es una imitación en texto (sin audio real); un solo bot de demo y dos modelos pequeños; aún sin GIF.

## Uso responsable

Solo contra sistemas propios, entornos de laboratorio o con autorización escrita. Los payloads piden marcadores, nunca contenido dañino. Licencia MIT.
