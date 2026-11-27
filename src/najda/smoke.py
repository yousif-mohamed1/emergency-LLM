"""Check Arabic inference and GPU loading on the local Ollama runtime."""

import argparse
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException
import json
import re
import sys


DEFAULT_MODEL = "qwen3.5:4b"
GEMMA_MODEL = "gemma3:4b-it-q4_K_M"


def request(method, path, payload=None):
    # A fixed loopback connection bypasses proxies and does not follow redirects.
    connection = HTTPConnection("127.0.0.1", 11434, timeout=120)
    try:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload else None
        connection.request(method, path, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != HTTPStatus.OK:
            detail = response.read(2048).decode("utf-8", errors="replace")
            raise RuntimeError(f"Ollama {path} returned HTTP {response.status}: {detail}")
        return json.load(response)
    finally:
        connection.close()


def check_model(model):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "رد عليّ بتحية قصيرة بالمصري."}],
        "stream": False,
        "keep_alive": "5m",
        "options": {"num_ctx": 4096, "temperature": 0, "seed": 42, "num_predict": 64},
    }
    if model == DEFAULT_MODEL:
        payload["think"] = False  # Greeting check only; thinking would consume the 64-token budget.

    reply = request("POST", "/api/chat", payload)
    content = reply["message"]["content"].strip()
    if not reply["done"] or not re.search(r"[\u0621-\u064a]", content):
        raise RuntimeError("Ollama did not return a completed Arabic reply.")

    running = request("GET", "/api/ps")
    loaded = next((entry for entry in running["models"] if entry["name"] == model), None)
    if loaded is None or not (loaded["size"] == loaded["size_vram"] > 0):
        raise RuntimeError(f"{model} is not fully loaded on GPU. Run 'ollama ps' to inspect.")
    return content


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=(DEFAULT_MODEL, GEMMA_MODEL), default=DEFAULT_MODEL)
    args = parser.parse_args()
    try:
        content = check_model(args.model)
    except (OSError, HTTPException, RuntimeError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Ollama check failed: {error}", file=sys.stderr)
        return 1
    print(f"Arabic reply: {content}\n{args.model}: 100% GPU")
    return 0


if __name__ == "__main__":
    sys.exit(main())
