"""
Endpoint backend siap pakai untuk mengelola karakter GLB terpisah per user_id.
Setiap user mendapat direktori sendiri di `./storage/users/<user_id>/character.glb`.

Jalankan:
  python server/endpoint_per_user.py

Endpoint URL lokal:
  http://0.0.0.0:8080/api/user-character
"""

import asyncio
import base64
import json
import os
import re
import urllib.request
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

    def do_POST(self) -> None:
        if self.path not in ("/api/user-character", "/api/face-to-glb"):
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

        # Jika user sudah punya karakter tersimpan, pakai file miliknya sendiri
        if not os.path.exists(user_glb_path):
            # Jika ada template_character.glb, salin sebagai karakter awal user baru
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


async def request_user_character_async(
    user_id: str,
    job_id: str = "",
    base_url: str = "http://127.0.0.1:8080",
    timeout: float = 30.0,
) -> bytes:
    """Minta karakter GLB milik `user_id` dari endpoint; kembalikan byte GLB.

    Raise RuntimeError jika server membalas ok=false.
    """

    def _call() -> dict:
        req = urllib.request.Request(
            f"{base_url}/api/user-character",
            data=json.dumps({"user_id": user_id, "job_id": job_id}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-User-Id": user_id},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    data = await asyncio.to_thread(_call)
    if not data.get("ok"):
        raise RuntimeError(data.get("error") or "Permintaan karakter gagal.")
    return base64.b64decode(data["glb_base64"])


def main() -> None:
    os.makedirs(STORAGE_ROOT, exist_ok=True)
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), UserCharacterHandler)
    print(f"Endpoint aktif di http://{host}:{port}/api/user-character")
    server.serve_forever()


if __name__ == "__main__":
    main()
