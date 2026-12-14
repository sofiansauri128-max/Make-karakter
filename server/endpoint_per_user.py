"""
Endpoint backend siap pakai untuk mengelola karakter GLB terpisah per user_id.
Setiap user mendapat direktori sendiri di `./storage/users/<user_id>/character.glb`.

Mendukung:
- GET  / dan GET /health -> status server aktif (200 JSON)
- GET  /api/user-character -> informasi status endpoint (200 JSON)
- POST /api/user-character atau /api/face-to-glb -> kembalikan karakter GLB per user_id
"""

import base64
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORAGE_ROOT = os.path.join(BASE_DIR, "storage", "users")
DEFAULT_TEMPLATE_GLB = os.path.join(BASE_DIR, "template_character.glb")


def sanitize_user_id(raw_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", str(raw_id or "").strip())
    return cleaned[:64] if cleaned else "default_user"


class UserCharacterHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, obj: dict) -> None:
        encoded = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/health", "/api/user-character", "/api/face-to-glb"):
            self._send_json(
                200,
                {
                    "ok": True,
                    "status": "running",
                    "endpoint": "/api/user-character",
                    "method_required_for_glb": "POST",
                },
            )
            return
        self._send_json(404, {"ok": False, "error": "Endpoint tidak ditemukan."})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path not in ("/api/user-character", "/api/face-to-glb"):
            self._send_json(404, {"ok": False, "error": "Endpoint tidak ditemukan."})
            return

        length = int(self.headers.get("Content-Length", "0"))
        body_raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(body_raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"ok": False, "error": "JSON request tidak valid."})
            return

        header_uid = self.headers.get("X-User-Id", "")
        user_id = sanitize_user_id(payload.get("user_id") or header_uid)
        user_dir = os.path.join(STORAGE_ROOT, user_id)
        os.makedirs(user_dir, exist_ok=True)
        user_glb_path = os.path.join(user_dir, "character.glb")

        if not os.path.exists(user_glb_path):
            if os.path.exists(DEFAULT_TEMPLATE_GLB):
                with open(DEFAULT_TEMPLATE_GLB, "rb") as tf:
                    with open(user_glb_path, "wb") as uf:
                        uf.write(tf.read())
            else:
                self._send_json(
                    200,
                    {
                        "ok": False,
                        "user_id": user_id,
                        "error": (
                            f"Belum ada karakter untuk user '{user_id}'. "
                            "Letakkan file GLB di storage/users/<user_id>/character.glb "
                            "atau sediakan server/template_character.glb."
                        ),
                    },
                )
                return

        with open(user_glb_path, "rb") as f:
            glb_bytes = f.read()

        self._send_json(
            200,
            {
                "ok": True,
                "user_id": user_id,
                "job_id": str(payload.get("job_id", "")),
                "glb_base64": base64.b64encode(glb_bytes).decode("ascii"),
                "error": "",
            },
        )


def main() -> None:
    os.makedirs(STORAGE_ROOT, exist_ok=True)
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), UserCharacterHandler)
    print(f"Endpoint aktif di http://{host}:{port}/api/user-character")
    server.serve_forever()


if __name__ == "__main__":
    main()
