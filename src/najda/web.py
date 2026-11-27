"""Loopback-only browser interface for the local research prototype."""

import argparse
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
from pathlib import Path
import secrets
from threading import Lock
from time import perf_counter
from uuid import uuid4
import webbrowser

import yaml

from .extract import CONTEXT_TOKENS, PROMPT_VERSION, ExtractionError, extract_flags, understand, unsure_flags
from .rules import load_config, score_flags
from .smoke import DEFAULT_MODEL


MAX_REPORT_LENGTH = 4000
ASSETS = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


def ollama_status():
    connection = HTTPConnection("127.0.0.1", 11434, timeout=3)
    try:
        connection.request("GET", "/api/tags")
        response = connection.getresponse()
        if response.status != 200:
            raise OSError("Ollama unavailable")
        models = json.load(response)["models"]
        installed = any(m.get("name") == DEFAULT_MODEL for m in models)
        return {"ready": installed, "message": "Ollama connected · Qwen installed" if installed else "Qwen model not installed"}
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return {"ready": False, "message": "Ollama is not reachable. Open Ollama, then check again."}
    finally:
        connection.close()


def analyze_report(report, language, config_dir):
    started = perf_counter()
    config, recommendations = load_config(config_dir)
    cleaned = []
    notes = understand(report)
    replies = []
    flags = extract_flags(report, on_cleanup=cleaned.extend, on_reply=replies.append, notes=notes)
    unsure = unsure_flags(replies[-1]) if replies else ()
    result = score_flags(report, flags, config, recommendations, language=language, uncertain=unsure)
    if cleaned:
        result.cleared_flags = list(dict.fromkeys((*cleaned, *result.cleared_flags)))
        result.needs_human_review = True
        result.review_reasons.append("Extractor cleared unsupported flags: " + ", ".join(cleaned))
    return {
        **result.model_dump(mode="json"),
        "incident_id": str(uuid4()), "source": "text", "turn": 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "language": language, "report": report, "understanding": notes,
        "model": {"name": DEFAULT_MODEL, "prompt_version": PROMPT_VERSION,
                  "rules_version": config.version, "fallback_used": False},
        "latency_ms": round((perf_counter() - started) * 1000),
    }


class LocalServer(ThreadingHTTPServer):
    # Local development UI only; do not expose http.server to the network.
    # https://docs.python.org/3.14/library/http.server.html
    daemon_threads = True

    def __init__(self, port, config_dir, *, analyzer=analyze_report, health=ollama_status):
        self.config_dir = Path(config_dir).resolve()
        load_config(self.config_dir)  # Fail early instead of presenting an unusable UI.
        self.analyzer = analyzer
        self.health = health
        self.inference_lock = Lock()
        self.token = secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *_args):
        pass  # Never persist report text, query strings or model replies in access logs.

    def reply(self, status, payload, content_type="application/json"):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if content_type == "application/json" else payload
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def local_request(self):
        hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        if self.headers.get("Host") not in hosts:
            self.reply(403, {"error": "Open this interface using its local address."})
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {"http://" + host for host in hosts}:
            self.reply(403, {"error": "Cross-origin requests are not allowed."})
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            self.reply(200, files("najda").joinpath("ui", name).read_bytes(), mime)
        elif self.path == "/api/status":
            try:
                config, _ = load_config(self.server.config_dir)
                self.reply(200, {**self.server.health(), "model": DEFAULT_MODEL, "context": CONTEXT_TOKENS,
                                 "prompt_version": PROMPT_VERSION,
                                 "rules_version": config.version, "rules_status": config.status,
                                 "ambulance_threshold": config.ambulance_send_threshold,
                                 "max_report_length": MAX_REPORT_LENGTH, "token": self.server.token})
            except (OSError, ValueError, yaml.YAMLError):
                self.reply(503, {"error": "Rules configuration is invalid. Check the config folder and restart."})
        elif self.path == "/favicon.ico":
            self.reply(204, b"", "image/x-icon")
        else:
            self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not self.local_request():
            return
        if self.path != "/api/analyze":
            self.reply(404, {"error": "Not found"})
            return
        if not secrets.compare_digest(self.headers.get("X-Najda-Token", ""), self.server.token):
            self.reply(403, {"error": "Session expired. Refresh the page and try again."})
            return
        if self.headers.get_content_type() != "application/json" or self.headers.get("Transfer-Encoding"):
            self.reply(415, {"error": "Send a JSON request with Content-Length."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                self.reply(413, {"error": "Request is too large or empty."})
                return
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict) or set(body) != {"report", "language"}:
                raise ValueError("Expected report and language")
            report, language = body["report"], body["language"]
            if not isinstance(report, str) or not report.strip() or len(report) > MAX_REPORT_LENGTH:
                raise ValueError("Enter a report between 1 and 4,000 characters.")
            if language not in ("en", "ar-EG"):
                raise ValueError("Choose English or Egyptian Arabic.")
        except (ValueError, UnicodeError, OSError) as error:
            self.reply(400, {"error": str(error) if isinstance(error, ValueError) else "Invalid request."})
            return
        if not self.server.inference_lock.acquire(blocking=False):
            self.reply(409, {"error": "Another report is being analyzed. Wait for it to finish, then retry."})
            return
        try:
            self.reply(200, self.server.analyzer(report, language, self.server.config_dir))
        except ExtractionError:
            self.reply(503, {"error_code": "extraction_failed", "error": "Qwen replied, but its response failed the fact-format or quote checks. Retry the analysis; if it keeps failing, have a human review the report. No recommendation was produced."})
        except TimeoutError:
            self.reply(504, {"error_code": "model_timeout", "error": "Qwen took too long to respond. Wait for it to finish, then retry. No recommendation was produced."})
        except (OSError, HTTPException, RuntimeError):
            self.reply(503, {"error_code": "model_unavailable", "error": "The local model request failed. Check that Ollama is running and Qwen is installed, then retry. No recommendation was produced."})
        except (ValueError, yaml.YAMLError):
            self.reply(503, {"error_code": "validation_failed", "error": "The report or rules could not be validated. Restart NAJDA after code or configuration changes. No recommendation was produced."})
        except Exception:
            self.reply(500, {"error": "Analysis failed unexpectedly. No recommendation was produced."})
        finally:
            self.server.inference_lock.release()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--config-dir", type=Path, default=Path("config"))
    parser.add_argument("--open", action="store_true", help="Open the interface in your browser")
    args = parser.parse_args(argv)
    try:
        server = LocalServer(args.port, args.config_dir)
    except (OSError, ValueError, yaml.YAMLError) as error:
        parser.exit(1, f"Cannot start NAJDA: {error}\n")
    address = f"http://127.0.0.1:{server.server_port}"
    print(f"NAJDA local interface: {address}\nPress Ctrl+C to stop.", flush=True)
    if args.open:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
