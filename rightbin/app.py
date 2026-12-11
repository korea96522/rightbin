"""Flask application: HTML shell + JSON API for the RightBin judge."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from .engine import Catalog, Judge
from .store import Store

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB = BASE_DIR / "var" / "rightbin.db"


def create_app(
    catalog: Catalog | None = None,
    store: Store | None = None,
    db_path: str | Path | None = None,
) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    catalog = catalog or Catalog()
    judge = Judge(catalog)
    store = store or Store(db_path or os.environ.get("RIGHTBIN_DB", DEFAULT_DB))

    app.extensions["rightbin"] = {"catalog": catalog, "judge": judge, "store": store}

    # -- pages -----------------------------------------------------------
    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/api/health")
    def health() -> Response:
        return jsonify(
            {
                "ok": True,
                "items": len(catalog.items),
                "profiles": len(catalog.profiles),
                "questions": len(catalog.questions),
            }
        )

    # -- catalog ---------------------------------------------------------
    @app.get("/api/search")
    def search() -> Response:
        query = request.args.get("q", "")
        limit = min(int(request.args.get("limit", 8)), 20)
        return jsonify({"query": query, "results": catalog.search(query, limit)})

    @app.get("/api/items")
    def items() -> Response:
        payload = catalog.browse()
        if request.args.get("compact") == "1":
            payload = [
                {k: entry[k] for k in ("id", "name", "category", "route", "routeLabel")}
                for entry in payload
            ]
        return jsonify({"items": payload, "count": len(payload)})

    @app.get("/api/factors")
    def factors() -> Response:
        return jsonify({"factors": catalog.factors, "equivalences": catalog.equivalences})

    @app.get("/api/related/<item_id>")
    def related(item_id: str) -> Response:
        try:
            return jsonify({"items": catalog.related(item_id)})
        except KeyError:
            return jsonify({"error": "unknown_item", "itemId": item_id}), 404

    @app.get("/api/item/<item_id>")
    def item_detail(item_id: str) -> Response:
        answers = _answers_from(request)
        settings = store.settings()
        overrides = settings.get("overrides", {})
        try:
            result = judge.judge(item_id, answers, overrides)
        except KeyError:
            return jsonify({"error": "unknown_item", "itemId": item_id}), 404
        return jsonify(result)

    @app.post("/api/judge")
    def judge_endpoint() -> Response:
        body = request.get_json(silent=True) or {}
        item_id = body.get("itemId")
        if not item_id:
            return jsonify({"error": "itemId_required"}), 400
        answers = body.get("answers") or {}
        overrides = body.get("overrides")
        if overrides is None:
            overrides = store.settings().get("overrides", {})
        try:
            result = judge.judge(item_id, answers, overrides)
        except KeyError:
            return jsonify({"error": "unknown_item", "itemId": item_id}), 404
        except ValueError as exc:
            return jsonify({"error": "bad_answer", "message": str(exc)}), 400
        return jsonify(result)

    # -- ledger ----------------------------------------------------------
    @app.post("/api/log")
    def log_verdict() -> Response:
        body = request.get_json(silent=True) or {}
        item_id = body.get("itemId")
        if not item_id:
            return jsonify({"error": "itemId_required"}), 400
        try:
            result = judge.judge(item_id, body.get("answers") or {}, store.settings().get("overrides", {}))
        except KeyError:
            return jsonify({"error": "unknown_item", "itemId": item_id}), 404
        verdict = result["verdict"]
        entry = store.log(
            item_id=result["item"]["id"],
            item_name=result["item"]["name"],
            route=verdict["route"],
            bin_label=verdict["bin"],
            weight_g=verdict["impact"]["weightG"],
            diverted_g=verdict["impact"]["divertedG"],
            co2e_g=verdict["impact"]["co2eG"],
            answers=result["answers"],
        )
        return jsonify({"logged": entry, "stats": store.stats(), "verdict": verdict})

    @app.get("/api/log")
    def recent() -> Response:
        limit = min(int(request.args.get("limit", 8)), 50)
        return jsonify({"entries": store.recent(limit)})

    @app.get("/api/stats")
    def stats() -> Response:
        return jsonify(store.stats())

    # -- settings --------------------------------------------------------
    @app.get("/api/settings")
    def get_settings() -> Response:
        settings = store.settings()
        return jsonify(
            {
                "overrides": {**catalog.default_overrides(), **settings.get("overrides", {})},
                "pack": catalog.packs[catalog.default_pack],
                "fields": catalog.override_fields,
            }
        )

    @app.put("/api/settings")
    def put_settings() -> Response:
        body = request.get_json(silent=True) or {}
        overrides = body.get("overrides")
        if not isinstance(overrides, dict):
            return jsonify({"error": "overrides_object_required"}), 400
        allowed = {field["id"] for field in catalog.override_fields}
        clean = {key: value for key, value in overrides.items() if key in allowed}
        merged = {**catalog.default_overrides(), **store.settings().get("overrides", {}), **clean}
        store.save_settings({"overrides": merged})
        return jsonify({"overrides": merged})

    @app.errorhandler(404)
    def not_found(_error: Any) -> Response:
        if request.path.startswith("/api/"):
            return jsonify({"error": "not_found"}), 404
        return render_template("index.html"), 404

    return app


def _answers_from(request_obj: Any) -> dict[str, str]:
    raw = request_obj.args.get("answers")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return {str(k): str(v) for k, v in parsed.items()}
        except json.JSONDecodeError:
            return {}
    return {
        key: value
        for key, value in request_obj.args.items()
        if key.startswith("q_")
    }
