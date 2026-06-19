from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import shutil
import sqlite3
from urllib.parse import urlparse


ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", ROOT), "RiyaadHospital")
DB_PATH = os.path.join(DATA_DIR, "riyaad.sqlite3")
OLD_DB_PATH = os.path.join(ROOT, "riyaad.sqlite3")


def prepare_database_file():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(OLD_DB_PATH) and not os.path.exists(DB_PATH):
        shutil.copy2(OLD_DB_PATH, DB_PATH)


def get_connection():
    prepare_database_file()
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS app_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            data TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    return conn


class RiyaadHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/db":
            self.handle_get_db()
            return
        if path == "/":
            self.path = "/riyad.html"
        super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/db":
            self.handle_post_db()
            return
        self.send_error(404, "Not found")

    def handle_get_db(self):
        conn = get_connection()
        row = conn.execute("SELECT data FROM app_state WHERE id = 1").fetchone()
        conn.close()
        payload = row[0] if row else "{}"
        self.send_json(json.loads(payload))

    def handle_post_db(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return

        conn = get_connection()
        conn.execute(
            """
            INSERT INTO app_state (id, data, updated_at)
            VALUES (1, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(id) DO UPDATE SET
                data = excluded.data,
                updated_at = CURRENT_TIMESTAMP
            """,
            (json.dumps(data, ensure_ascii=False),),
        )
        conn.commit()
        conn.close()
        self.send_json({"ok": True})

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    prepare_database_file()
    os.chdir(ROOT)
    port = int(os.environ.get("PORT", 8000))
    server = ThreadingHTTPServer(("0.0.0.0", port), RiyaadHandler)
    print(f"Riyaad Hospital site running on port {port}")
    print(f"SQLite database: {DB_PATH}")
    server.serve_forever()
