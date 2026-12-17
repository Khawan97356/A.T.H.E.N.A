"""Faux serveur Ollama pour les tests d'intégration.

Répond à /api/tags, /api/embed et /api/chat. Les embeddings sont
déterministes (dérivés du texte) et aucun modèle n'est chargé.

Usage, depuis services/api :
    python scripts/fake_ollama.py [port]
"""

import hashlib
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EMBED_DIM = 768


def fake_embedding(text: str) -> list[float]:
    """Vecteur normalisé déterministe dérivé du texte."""
    seed = text.encode("utf-8")
    values: list[float] = []
    block = 0

    while len(values) < EMBED_DIM:
        digest = hashlib.sha256(seed + block.to_bytes(4, "big")).digest()
        values.extend((byte - 127.5) / 127.5 for byte in digest)
        block += 1

    vector = values[:EMBED_DIM]
    norm = sum(value * value for value in vector) ** 0.5 or 1.0

    return [value / norm for value in vector]


class FakeOllamaHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, payload: dict):
        body = json.dumps(payload).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0].rstrip("/") == "/api/tags":
            self._send_json({"models": []})
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"

        try:
            data = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            data = {}

        path = self.path.split("?")[0].rstrip("/")

        if path == "/api/embed":
            inputs = data.get("input", [])

            if isinstance(inputs, str):
                inputs = [inputs]

            self._send_json(
                {
                    "model": data.get("model", ""),
                    "embeddings": [
                        fake_embedding(str(item))
                        for item in inputs
                    ],
                }
            )
        elif path == "/api/chat":
            self._send_json(
                {
                    "model": data.get("model", ""),
                    "message": {
                        "role": "assistant",
                        "content": "Réponse factice.",
                    },
                    "done": True,
                }
            )
        else:
            self.send_error(404)


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 11434

    server = ThreadingHTTPServer(("127.0.0.1", port), FakeOllamaHandler)

    print(f"Faux Ollama sur http://127.0.0.1:{port}", flush=True)

    server.serve_forever()

    return 0


if __name__ == "__main__":
    sys.exit(main())
