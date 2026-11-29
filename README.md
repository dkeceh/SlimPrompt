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

```bash
cd path/to/SlimPrompt
./start.sh
```

The server runs on port 2001 by default. A virtual environment is created automatically on first run.

Detached run with logging:

```bash
nohup venv/bin/python main.py > slimprompt.log 2>&1 &
```

## Configuration (`config.json`)

Port and target URL live in a separate config file so you can change them without touching the code:

```json
{
  "port": 2001,
  "freellm_url": "http://localhost:3001/v1",
  "use_llmlingua": false
}
```

- `port`: SlimPrompt server port.
- `freellm_url`: the base URL of your **target LLM API**. Despite the historical name, it accepts the base URL of *any* OpenAI-compatible provider (not just FreeLLMAPI).
- `use_llmlingua`: set `true` to enable LLMLingua-2 (requires `venv/bin/pip install llmlingua`).

Environment variables `PORT`, `FREELM_URL`, and `USE_LLMLINGUA` act as defaults when the config file is missing.

### Pointing at Any Provider

To target a different provider, just set `freellm_url` to its OpenAI-compatible base URL. No code change is required — the proxy logic is provider-agnostic, and your provider API key is passed through unchanged via the `Authorization` header.

| Provider | `freellm_url` value |
|---|---|
| FreeLLMAPI (local router, default) | `http://localhost:3001/v1` |
| OpenRouter | `https://openrouter.ai/api/v1` |
| Google Gemini (OpenAI-compatible endpoint) | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Groq | `https://api.groq.com/openai/v1` |
| OpenAI | `https://api.openai.com/v1` |
| Ollama (local) | `http://localhost:11434/v1` |

> Anthropic Claude's native API is not OpenAI-compatible, so point SlimPrompt at an OpenAI-compatible route for it (e.g. Claude via OpenRouter) rather than the native Anthropic endpoint.

## OpenCode Setup

Add a provider to your OpenCode config (`~/.config/opencode/opencode.json`), inside the `"providers"` block:

```json
"freellm-slim": {
  "name": "FreeLLM via SlimPrompt",
  "package": "@opencode/ai/providers/openai-compatible",
  "env": [ "FREE_LLMAPI_KEY" ],
  "settings": {
    "baseURL": "http://localhost:2001/v1",
    "apiKey": "your-freellmapi-key"
  },
  "models": {
    "auto": { "name": "Auto (router via SlimPrompt)" }
  }
}
```

Then use the model `freellm-slim/auto` in OpenCode. Restart OpenCode after editing the config.

> When targeting a provider other than FreeLLMAPI, keep `baseURL` as SlimPrompt's address (`http://localhost:2001/v1`) and set `apiKey` to that provider's key — SlimPrompt passes it through to the target defined in `config.json`.

## Requirements

- Python 3.9+
- [requirements.txt](requirements.txt): fastapi, uvicorn, httpx

## License

MIT — see [LICENSE](LICENSE).
