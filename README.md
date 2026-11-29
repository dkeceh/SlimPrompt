# SlimPrompt

SlimPrompt is a local prompt-compression and optimization reverse proxy for OpenCode and OpenAI-compatible LLM APIs. It trims stacked blank lines, clips long tool/log output (e.g. grep/read results), and optionally uses LLMLingua-2 for token-saving compression before forwarding requests to your target LLM API. The target can be any OpenAI-compatible provider (FreeLLMAPI, OpenRouter, Groq, Google Gemini, OpenAI, local Ollama, and others).

## How It Works

```
Client (OpenCode / app)
  -> SlimPrompt (http://localhost:2001/v1)
  -> Target LLM API (any OpenAI-compatible provider, configured in config.json)
  -> Model (Groq, Gemini, OpenRouter, OpenAI, Ollama, ...)
```

Compression rules:
- **System prompts and the latest message are never compressed** — tool-calling schemas in the system prompt must stay intact.
- **Tool output** (file reads, logs, diffs) is cleaned: blank-line collapse, trailing whitespace removal, and head/tail trimming when it exceeds 3500 characters.
- **Old chat history** is trimmed to 2500 characters per message.
- **Optional LLMLingua-2** semantic compression (off by default) for CPU-friendly token savings.

## Running the Server

The server is pure Python — it runs on **macOS, Linux, and Windows** identically. Only the startup script differs.

### macOS / Linux
```bash
cd path/to/SlimPrompt
./start.sh
```

### Windows (Command Prompt)
```cmd
cd path\to\SlimPrompt
start.bat
```

### Windows (PowerShell)
```powershell
cd path\to\SlimPrompt
powershell -ExecutionPolicy Bypass -File start.ps1
```

### Manual (any platform)
```bash
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python main.py
```

The server runs on port 2001 by default. A virtual environment is created automatically on first run by the startup scripts.

### Detached / Background Run

**macOS / Linux:**
```bash
nohup venv/bin/python main.py > slimprompt.log 2>&1 &
```

**Windows (PowerShell):**
```powershell
Start-Process -NoNewWindow -FilePath "venv\Scripts\python.exe" -ArgumentList "main.py" -RedirectStandardOutput "slimprompt.log" -RedirectStandardError "slimprompt.log"
```

Or run as a Windows Service / systemd service for production — see [DEPLOYMENT.md](DEPLOYMENT.md) (if created).

## Configuration (`config.json`)

Port and target URL live in a separate config file so you can change them without touching the code:

```json
{
  "port": 2001,
  "target_url": "http://localhost:3001/v1",
  "use_llmlingua": false,
  "compression_rate": 0.6
}
```

- `port`: SlimPrompt server port.
- `target_url`: the base URL of your **target LLM API** — any OpenAI-compatible provider (FreeLLMAPI, OpenRouter, Groq, Google Gemini, OpenAI, Ollama, ...).
- `use_llmlingua`: set `true` to enable LLMLingua-2 semantic compression (requires `venv/bin/pip install llmlingua`).
- `compression_rate`: target token retention ratio (0.0–1.0) when LLMLingua-2 is enabled. Lower = more aggressive compression. Default `0.6` keeps ~60% of tokens.

Environment variables `PORT`, `TARGET_URL`, `USE_LLMLINGUA`, and `COMPRESSION_RATE` act as defaults when the config file is missing.

### Pointing at Any Provider

To target a different provider, just set `target_url` to its OpenAI-compatible base URL. No code change is required — the proxy logic is provider-agnostic, and your provider API key is passed through unchanged via the `Authorization` header.

| Provider | `target_url` value |
|---|---|
| FreeLLMAPI (local router, default) | `http://localhost:3001/v1` |
| OpenRouter | `https://openrouter.ai/api/v1` |
| Google Gemini (OpenAI-compatible endpoint) | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Groq | `https://api.groq.com/openai/v1` |
| OpenAI | `https://api.openai.com/v1` |
| Ollama (local) | `http://localhost:11434/v1` |

> Anthropic Claude's native API is not OpenAI-compatible, so point SlimPrompt at an OpenAI-compatible route for it (e.g. Claude via OpenRouter) rather than the native Anthropic endpoint.

## LLMLingua-2 Semantic Compression

When `"use_llmlingua": true` is set in `config.json`, SlimPrompt loads **LLMLingua-2** (a BERT-base multilingual model) to semantically compress older chat history (`user`/`assistant` messages before the last two turns). This goes beyond the rule-based cleanup (blank-line collapse, head/tail trim).

### Requirements
- Install extra dependencies: `venv/bin/pip install llmlingua` (pulls `torch`, `transformers`, `accelerate` — ~1.5–2 GB download).
- **RAM**: additional ~600–800 MB for the model on CPU.
- **Startup**: +3–8 seconds to load the model.
- **Per-request latency**: +50–200 ms (CPU inference) for messages that exceed 800 chars after rule-based cleaning.

### Effects & Trade-offs
| Aspect | With LLMLingua-2 ON | With LLMLingua-2 OFF (default) |
|---|---|---|
| **Token savings** | ~40% reduction on older history (`compression_rate=0.6`) | Rule-based only (~10–20% on verbose logs) |
| **Code integrity** | Preserved via `force_tokens` (braces, brackets, keywords, newlines) | Preserved by regex rules only |
| **Determinism** | Probabilistic (minor variance between runs) | Fully deterministic |
| **Failure mode** | Falls back silently to rule-based text if compression errors | N/A |
| **Scope** | Only messages with `idx < total - 2` (never system, never last 2) | Same scope, simpler logic |

### When to enable
- You hit context-window limits or rate limits on free tiers (Groq, Gemini free, OpenRouter free).
- Long coding sessions with many file reads / tool outputs in history.
- Willing to trade ~100 ms/request and ~700 MB RAM for ~40% token savings on history.

### When to keep OFF (default)
- RAM < 2 GB or CPU-bound environment.
- Using paid/large-context providers (OpenAI, OpenRouter paid, Anthropic via OpenRouter) where token budget isn't tight.
- Need fully deterministic compression for reproducibility.

### Tuning `compression_rate`
- Range: `0.0` (max compression) to `1.0` (no compression).
- Default `0.6` = keep 60% of tokens, drop 40%.
- Lower (e.g. `0.4`) = more aggressive, higher risk of losing nuance.
- Higher (e.g. `0.8`) = gentler, less savings.

## OpenCode Setup

Add a provider to your OpenCode config (`~/.config/opencode/opencode.json`), inside the `"providers"` block:

```json
"slimprompt": {
  "name": "SlimPrompt",
  "package": "@opencode/ai/providers/openai-compatible",
  "env": [ "SLIMPROMPT_API_KEY" ],
  "settings": {
    "baseURL": "http://localhost:2001/v1",
    "apiKey": "your-provider-api-key"
  },
  "models": {
    "auto": { "name": "Auto (via SlimPrompt)" }
  }
}
```

Then use the model `slimprompt/auto` in OpenCode. Restart OpenCode after editing the config.

> Set `apiKey` to the API key of whichever LLM provider you configured in `config.json` (`target_url`). SlimPrompt passes the `Authorization` header through unchanged to that target.

## Requirements

- Python 3.9+
- [requirements.txt](requirements.txt): fastapi, uvicorn, httpx

## License

MIT — see [LICENSE](LICENSE).
