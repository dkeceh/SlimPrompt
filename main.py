import json
import os
import re
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, Response

def load_config():
    cfg = {
        "port": int(os.getenv("PORT", "2001")),
        "target_url": os.getenv("TARGET_URL", "http://localhost:3001/v1"),
        "use_llmlingua": os.getenv("USE_LLMLINGUA", "false").lower() in ("true", "1", "yes"),
        "compression_rate": float(os.getenv("COMPRESSION_RATE", "0.6")),
    }
    cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    if os.path.exists(cfg_path):
        with open(cfg_path) as f:
            cfg.update(json.load(f))
    return cfg

CONFIG = load_config()
app = FastAPI(title="SlimPrompt")

TARGET_BASE_URL = CONFIG["target_url"].rstrip("/")
USE_LLMLINGUA = CONFIG["use_llmlingua"]

compressor = None
if USE_LLMLINGUA:
    try:
        from llmlingua import PromptCompressor
        compressor = PromptCompressor(
            model_name="microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank",
            use_llmlingua2=True,
            device_map="cpu"
        )
        print("[SlimPrompt] LLMLingua-2 loaded successfully.")
    except Exception as e:
        print(f"[SlimPrompt] LLMLingua not active ({e}). Using rule-based compression.")

def clean_code_or_log(text: str, max_chars: int = 4000) -> str:
    text = re.sub(r'\n\s*\n+', '\n\n', text)
    text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)
    if len(text) > max_chars:
        half = max_chars // 2
        omitted = len(text) - max_chars
        text = f"{text[:half]}\n\n... [{omitted} characters trimmed by SlimPrompt] ...\n\n{text[-half:]}"
    return text

def optimize_messages(messages: list) -> list:
    optimized = []
    total = len(messages)
    
    for idx, msg in enumerate(messages):
        role = msg.get("role")
        content = msg.get("content")
        
        # Keep system message, latest user prompt, or non-string content unchanged
        if role == "system" or idx == total - 1 or not isinstance(content, str):
            optimized.append(msg)
            continue

        new_msg = dict(msg)
        if role == "tool":
            new_msg["content"] = clean_code_or_log(content, max_chars=3500)
        elif role in ("user", "assistant") and idx < total - 2:
            cleaned = clean_code_or_log(content, max_chars=2500)
            if compressor and len(cleaned) > 800:
                try:
                    res = compressor.compress_prompt(
                        cleaned,
                        rate=CONFIG.get("compression_rate", 0.6),
                        force_tokens=['\n', '{', '}', '(', ')', ';', 'def ', 'function ', 'const ', 'import ']
                    )
                    cleaned = res.get("compressed_prompt", cleaned)
                except Exception:
                    pass
            new_msg["content"] = cleaned
        else:
            new_msg["content"] = clean_code_or_log(content, max_chars=4000)
            
        optimized.append(new_msg)
    return optimized

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"])
async def proxy(request: Request, path: str):
    subpath = path[3:] if path.startswith("v1/") else path
    target_url = f"{TARGET_BASE_URL}/{subpath}".rstrip("/")

    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")}

    if request.method in ("GET", "HEAD", "OPTIONS"):
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.request(request.method, target_url, headers=headers)
            return Response(content=resp.content, status_code=resp.status_code, headers=dict(resp.headers))

    try:
        body = await request.json()
    except Exception:
        body = None

    if isinstance(body, dict) and "messages" in body and isinstance(body["messages"], list):
        body["messages"] = optimize_messages(body["messages"])

    is_stream = isinstance(body, dict) and body.get("stream", False)

    if is_stream:
        async def event_stream():
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream("POST", target_url, json=body, headers=headers) as resp:
                    async for chunk in resp.aiter_bytes():
                        yield chunk
        return StreamingResponse(event_stream(), media_type="text/event-stream")

    async with httpx.AsyncClient(timeout=120.0) as client:
        if body is not None:
            resp = await client.post(target_url, json=body, headers=headers)
        else:
            raw_body = await request.body()
            resp = await client.post(target_url, content=raw_body, headers=headers)
        return Response(content=resp.content, status_code=resp.status_code, headers=dict(resp.headers))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(CONFIG["port"]))
