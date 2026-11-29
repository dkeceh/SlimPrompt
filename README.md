# SlimPrompt

SlimPrompt is a local prompt-compression and optimization reverse proxy for OpenCode and OpenAI-compatible LLM APIs. It trims stacked blank lines, clips long tool/log output (e.g. grep/read results), and optionally uses LLMLingua-2 for token-saving compression before forwarding requests to FreeLLMAPI (`http://localhost:3001/v1`).

## How It Works

```
Client (OpenCode / app)
  -> SlimPrompt (http://localhost:2001/v1)
  -> FreeLLMAPI (http://localhost:3001/v1)
  -> Free providers (Groq, Google AI Studio, OpenRouter, ...)
```

Compression rules:
- **System prompts and the latest message are never compressed** — tool-calling schemas in the system prompt must stay intact.
- **Tool output** (file reads, logs, diffs) is cleaned: blank-line collapse, trailing whitespace removal, and head/tail trimming when it exceeds 3500 characters.
- **Old chat history** is trimmed to 2500 characters per message.
- **Optional LLMLingua-2** semantic compression (off by default) for CPU-friendly token savings.

## Running the Server

```bash
cd /Volumes/VGEN10S1T/Slimprompt   # or wherever you cloned it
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
- `freellm_url`: FreeLLMAPI endpoint (or any OpenAI-compatible API).
- `use_llmlingua`: set `true` to enable LLMLingua-2 (requires `venv/bin/pip install llmlingua`).

Environment variables `PORT`, `FREELM_URL`, and `USE_LLMLINGUA` act as defaults when the config file is missing.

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

## Requirements

- Python 3.9+
- [requirements.txt](requirements.txt): fastapi, uvicorn, httpx

## License

MIT — see [LICENSE](LICENSE).
