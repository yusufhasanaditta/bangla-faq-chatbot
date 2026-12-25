"""Run the chatbot: `python app.py` for the web page, `python app.py --cli` for the terminal."""

import argparse
import json
import sys
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from faqbot.engine import FaqBot

ROOT = Path(__file__).parent
MAX_BODY_BYTES = 8_192
MAX_QUESTION_CHARS = 500
ASK_PATHS = ("/ask", "/api/ask")  # the second one is used on Vercel
JSON_TYPE = "application/json"


def make_handler(bot: FaqBot, page: bytes) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode(), JSON_TYPE)

        def do_GET(self) -> None:
            if self.path != "/":
                return self._send_json(404, {"error": "Not found"})
            self._send(200, page, "text/html")

        def do_POST(self) -> None:
            if self.path not in ASK_PATHS:
                return self._send_json(404, {"error": "Not found"})
            try:
                size = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self._send_json(411, {"error": "Content-Length required"})
            if not 0 < size <= MAX_BODY_BYTES:
                self.close_connection = True
                return self._send_json(413, {"error": "প্রশ্নটি খুব বড়।"})
            try:
                question = json.loads(self.rfile.read(size))["question"]
            except (ValueError, KeyError, TypeError):
                return self._send_json(400, {"error": "Send JSON with a question"})
            if not isinstance(question, str) or not question.strip():
                return self._send_json(400, {"error": "একটি প্রশ্ন লিখুন।"})
            if len(question) > MAX_QUESTION_CHARS:
                return self._send_json(400, {"error": "প্রশ্নটি ছোট করে লিখুন।"})
            self._send_json(200, asdict(bot.ask(question)))

        def log_message(self, *_args) -> None:
            """Do not log requests; questions can contain personal details."""

    return Handler


def run_cli(bot: FaqBot) -> None:
    print("প্রশ্ন লিখুন (বের হতে q):")
    for line in sys.stdin:
        question = line.strip()
        if question.lower() == "q":
            break
        if not question:
            continue
        reply = bot.ask(question)
        print(f"বট: {reply.text}")
        for suggestion in reply.suggestions:
            print(f"   - {suggestion}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline Bangla FAQ chatbot")
    parser.add_argument("--cli", action="store_true", help="chat in the terminal")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--faq", type=Path, default=ROOT / "data" / "faq.json")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")

    try:
        bot = FaqBot.from_file(args.faq)
    except (OSError, ValueError) as error:
        sys.exit(f"Could not load the FAQ file: {error}")
    if args.cli:
        return run_cli(bot)

    page = (ROOT / "web" / "index.html").read_bytes()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(bot, page))
    print(f"Open http://127.0.0.1:{args.port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
