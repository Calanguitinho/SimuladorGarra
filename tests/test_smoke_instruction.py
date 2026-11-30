"""Smoke do cliente HTTP contra o backend iniciado no mesmo processo de teste."""
from __future__ import annotations

import asyncio
import logging

from backend.config import VisionConfig, load_backend_config
from backend.websocket_server import GripperWebSocketServer
from scripts.smoke_instruction import run_checks


def test_smoke_http_local_without_external_network(tmp_path):
    async def check():
        config = load_backend_config(
            host="127.0.0.1", port=0, log_level="ERROR",
            vision=VisionConfig(enabled=False),
        )
        server = GripperWebSocketServer(config, logger=logging.getLogger("smoke-instruction-test"))
        server.nl_log_path = tmp_path / "nl_log.jsonl"
        port = await server.start()
        try:
            code, rows = await run_checks(f"http://127.0.0.1:{port}", request_timeout=2)
            assert code == 0
            by_case = {row[0]: row for row in rows}
            assert by_case["Content-Type incorreto"][3] == "OK"
            assert by_case["JSON malformado"][3] == "OK"
            assert by_case["Corpo maior que 8 KiB"][3] == "OK"
            assert by_case["Duas requisições em menos de 1 s"][3] == "OK"
            assert by_case["Frase válida: dental_tool"][3] == "PULADO"
        finally:
            await server.stop()

    asyncio.run(check())
