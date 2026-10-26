# Free LLM Chatbot

A small FastAPI chatbot with an HTML/CSS/JavaScript frontend. It uses Ollama locally, so no paid API key is needed.

## Requirements
- Windows 10/11
- Python 3.10 or newer
- Ollama installed from https://ollama.com/download

## Run in PyCharm
1. Extract this ZIP and open the project folder in PyCharm.
2. Set the project interpreter to Python 3.10+ (Python 3.13 is supported).
3. Open the PyCharm Terminal in the project root.
4. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
5. Install/download the model (one-time; requires internet and disk space):
   ```powershell
   ollama pull mistral
   ```
6. Start the web app:
   ```powershell
   python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
   ```
7. Open http://127.0.0.1:8000

Keep the terminal/server running. Ollama must also be running for replies to work.

## Useful URLs
- Chat UI: http://127.0.0.1:8000
- Health check: http://127.0.0.1:8000/health
- API docs: http://127.0.0.1:8000/docs

## Troubleshooting
- `ollama` not recognized: install Ollama, then reopen PyCharm/terminal.
- Cannot connect to Ollama: open the Ollama desktop app or start the Ollama service.
- Model missing: run `ollama pull mistral`.
- Port 8000 in use: stop the other server or use `--port 8001`.
