from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.settings import (
    DEFAULT_CLOUD_MODEL,
    get_cloud_api_key,
    get_router_api_key,
    get_router_model,
    get_worker_api_key,
    get_worker_models_env,
)
from core.model_router import parse_worker_models_list
from database.supabase_sync import is_supabase_configured


class handler(BaseHTTPRequestHandler):
    """Vercel serverless health and mode discovery handler."""

    def do_GET(self) -> None:
        pool = parse_worker_models_list(get_worker_models_env())
        payload = {
            "ok": True,
            "mode": "vercel_web",
            "cloud_key_configured": bool(get_cloud_api_key()),
            "router_key_configured": bool(get_router_api_key()),
            "worker_key_configured": bool(get_worker_api_key()),
            "router_model": get_router_model(),
            "worker_pool_count": len(pool),
            "supabase_configured": is_supabase_configured(),
            "default_cloud_model": DEFAULT_CLOUD_MODEL,
        }
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)
