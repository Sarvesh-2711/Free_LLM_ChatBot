import os
from pathlib import Path
from collections import defaultdict, deque

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, TemplateNotFound
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
MAX_HISTORY_MESSAGES = 10
SYSTEM_PROMPT = "You are a helpful, friendly assistant. Answer clearly and accurately."

app = FastAPI(title="Free LLM Chatbot", version="1.0.0")
templates = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))
histories = defaultdict(lambda: deque(maxlen=MAX_HISTORY_MESSAGES))


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    temperature: float = Field(default=0.7, ge=0, le=2)
    history: list[dict] | None = None


class ChatResponse(BaseModel):
    reply: str
    model_used: str
    history: list[dict]


@app.get("/", response_class=HTMLResponse)
async def index():
    try:
        return templates.get_template("index.html").render()
    except TemplateNotFound as exc:
        raise HTTPException(status_code=500, detail="Missing templates/index.html") from exc


@app.get("/health")
async def health():
    try:
        async with httpx.AsyncClient(timeout=4) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            models = [m.get("name", "") for m in response.json().get("models", [])]
        found = any(m == OLLAMA_MODEL or m.startswith(OLLAMA_MODEL + ":") for m in models)
        return {
            "status": "ok" if found else "degraded",
            "backend": "ollama",
            "model": OLLAMA_MODEL,
            "model_available": found,
            "installed_models": models,
            "hint": "" if found else f"Run: ollama pull {OLLAMA_MODEL}"
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {
            "status": "degraded",
            "backend": "ollama",
            "model": OLLAMA_MODEL,
            "message": "Ollama is not reachable. Install/start Ollama, then run ollama pull mistral.",
            "error": str(exc)
        }


async def ask_ollama(messages: list[dict], temperature: float) -> str:
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": OLLAMA_MODEL,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": temperature},
                },
            )
            response.raise_for_status()
            data = response.json()
    except httpx.ConnectError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to Ollama. Install Ollama from https://ollama.com/download, then run 'ollama pull mistral'."
        ) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Ollama timed out. Try again.") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text or "Ollama request failed."
        if exc.response.status_code == 404:
            detail = f"Model '{OLLAMA_MODEL}' not found. Run: ollama pull {OLLAMA_MODEL}"
        raise HTTPException(status_code=502, detail=detail) from exc

    reply = (data.get("message") or {}).get("content", "").strip()
    if not reply:
        raise HTTPException(status_code=502, detail="Ollama returned an empty response.")
    return reply


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, session_id: str = "default"):
    user_text = request.message.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    history = histories[session_id]
    if request.history is not None:
        history.clear()
        for item in request.history[-MAX_HISTORY_MESSAGES:]:
            if (
                isinstance(item, dict)
                and item.get("role") in ("user", "assistant")
                and isinstance(item.get("content"), str)
                and item["content"].strip()
            ):
                history.append({"role": item["role"], "content": item["content"]})

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(list(history))
    messages.append({"role": "user", "content": user_text})

    reply = await ask_ollama(messages, request.temperature)

    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": reply})

    return ChatResponse(
        reply=reply,
        model_used=OLLAMA_MODEL,
        history=list(history),
    )


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
