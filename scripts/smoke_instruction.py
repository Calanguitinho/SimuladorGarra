#!/usr/bin/env python3
"""Verifica o contrato HTTP de /api/instruction contra um servidor local."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def _configure_console_encoding() -> None:
    """Usa UTF-8 no terminal para preservar acentos no Windows."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def _request_sync(url: str, *, method: str = "GET", body: bytes | None = None,
                  content_type: str | None = None, timeout: float = 5.0) -> tuple[int, bytes]:
    headers = {}
    if content_type is not None:
        headers["Content-Type"] = content_type
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


async def _request(base: str, path: str, *, method: str = "GET", payload: bytes | None = None,
                   content_type: str | None = None, timeout: float = 5.0) -> tuple[int, dict]:
    status, body = await asyncio.to_thread(
        _request_sync, base + path, method=method, body=payload,
        content_type=content_type, timeout=timeout,
    )
    try:
        decoded = json.loads(body.decode("utf-8")) if body else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        decoded = {"_body": body.decode("utf-8", errors="replace")[:200]}
    return status, decoded


def _instruction_body(text: str) -> bytes:
    return json.dumps({"text": text}, ensure_ascii=False).encode("utf-8")


def _print_table(rows: list[tuple[str, str, str, str]]) -> None:
    headers = ("Caso", "Esperado", "Obtido", "Resultado")
    widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(4)]
    print(" | ".join(value.ljust(widths[i]) for i, value in enumerate(headers)))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(" | ".join(value.ljust(widths[i]) for i, value in enumerate(row)))


async def run_checks(base: str, *, request_timeout: float = 5.0,
                     startup_timeout: float = 0.0) -> tuple[int, list[tuple[str, str, str, str]]]:
    base = base.rstrip("/")
    deadline = time.monotonic() + startup_timeout
    while True:
        try:
            health_status, _ = await _request(base, "/health", timeout=request_timeout)
            if health_status == 200:
                break
            error = f"health retornou HTTP {health_status}"
        except (OSError, TimeoutError, urllib.error.URLError) as exc:
            error = type(exc).__name__
        if time.monotonic() >= deadline:
            raise ConnectionError(f"Servidor local indisponível ({error}).")
        await asyncio.sleep(min(0.5, max(0, deadline - time.monotonic())))

    status_code, vision = await _request(base, "/api/vision/status", timeout=request_timeout)
    if status_code != 200:
        raise ConnectionError(f"Não foi possível consultar /api/vision/status (HTTP {status_code}).")
    can_pick = vision.get("can_request_pick") is True
    allowed_classes = vision.get("allowed_classes")
    if not isinstance(allowed_classes, list) or not all(isinstance(item, str) for item in allowed_classes):
        allowed_classes = ["dental_tool", "floss_holder"]

    rows: list[tuple[str, str, str, str]] = []
    failures = 0

    def add(case: str, expected: str, obtained: str, ok: bool | None, reason: str = "") -> None:
        nonlocal failures
        result = "OK" if ok is True else "FALHA" if ok is False else "PULADO"
        if ok is False:
            failures += 1
        if reason:
            obtained = f"{obtained} ({reason})"
        rows.append((case, expected, obtained, result))

    async def post(text: str, *, content_type: str = "application/json") -> tuple[int, dict]:
        return await _request(base, "/api/instruction", method="POST",
                              payload=_instruction_body(text), content_type=content_type,
                              timeout=request_timeout)

    cases = [
        ("JSON malformado", b'{"text":', "application/json"),
        ("Content-Type incorreto", _instruction_body("Pegue a pinça"), "text/plain"),
        ("Corpo maior que 8 KiB", b'{"text":"' + b"x" * 8200 + b'"}', "application/json"),
    ]
    for name, payload, content_type in cases:
        code, _ = await _request(base, "/api/instruction", method="POST", payload=payload,
                                 content_type=content_type, timeout=request_timeout)
        expected = {"JSON malformado": 400, "Content-Type incorreto": 415,
                    "Corpo maior que 8 KiB": 413}[name]
        add(name, f"HTTP {expected}", f"HTTP {code}", code == expected)

    code, body = await post("")
    add("Frase vazia", "HTTP 400", f"HTTP {code}", code == 400)
    code, body = await post("x" * 301)
    add("Frase maior que 300 caracteres", "HTTP 400", f"HTTP {code}", code == 400)

    # Um intervalo garante que os casos não sejam confundidos com o rate limit.
    last_text_request = time.monotonic()

    async def wait_rate_limit() -> None:
        nonlocal last_text_request
        delay = 1.05 - (time.monotonic() - last_text_request)
        if delay > 0:
            await asyncio.sleep(delay)

    async def wait_for_idle(timeout: float = 180.0) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            _, current = await _request(base, "/api/vision/status", timeout=request_timeout)
            operation = current.get("operation", {})
            stage = operation.get("stage", "idle") if isinstance(operation, dict) else "idle"
            if stage in {"idle", "completed", "failed", "cancelled", "error"}:
                return True
            await asyncio.sleep(0.25)
        return False

    class_phrases = {
        "dental_tool": "Pegue o instrumento dental",
        "floss_holder": "Pegue o fio dental",
    }
    if can_pick:
        for class_name in allowed_classes:
            phrase = class_phrases.get(class_name, "Pegue o " + class_name.replace("_", " "))
            await wait_rate_limit()
            code, body = await post(phrase)
            last_text_request = time.monotonic()
            task = body.get("task", {})
            accepted = body.get("accepted") is True and task.get("class_name") == class_name
            add(f"Frase válida: {class_name}", "HTTP 200 e classe aceita",
                f"HTTP {code}, accepted={body.get('accepted')}, classe={task.get('class_name')}",
                code == 200 and accepted)
            await wait_for_idle()

        for name, phrase in (
            ("Frase ambígua", "Pegue o instrumento dental e o fio dental"),
            ("Frase inválida", "Pegue um item sem classe conhecida"),
        ):
            await wait_rate_limit()
            code, body = await post(phrase)
            last_text_request = time.monotonic()
            task = body.get("task", {})
            clarification = task.get("needs_clarification") is True
            add(name, "HTTP 200, pede esclarecimento e não aceita",
                f"HTTP {code}, accepted={body.get('accepted')}, esclarecer={clarification}",
                code == 200 and body.get("accepted") is False and clarification)
    else:
        reason = "visão/captura desabilitada no servidor"
        for class_name in allowed_classes:
            add(f"Frase válida: {class_name}", "HTTP 200 e classe aceita", "—", None, reason)
        add("Frase ambígua", "HTTP 200 e esclarecimento", "—", None, reason)
        add("Frase inválida", "HTTP 200 e esclarecimento", "—", None, reason)

    await wait_rate_limit()
    first_code, _ = await post("Não pegue nada.")
    last_text_request = time.monotonic()
    second_code, _ = await post("Não pegue nada.")
    observed_ok = first_code != 429 and second_code == 429
    add("Duas requisições em menos de 1 s", "segunda HTTP 429",
        f"primeira HTTP {first_code}, segunda HTTP {second_code}", observed_ok)

    if can_pick:
        await wait_rate_limit()
        phrase = class_phrases.get(allowed_classes[0], "Pegue o " + allowed_classes[0].replace("_", " "))
        trigger_code, trigger = await post(phrase)
        last_text_request = time.monotonic()
        if trigger_code == 200 and trigger.get("accepted") is True:
            await asyncio.sleep(max(0, 1.05 - (time.monotonic() - last_text_request)))
            _, current = await _request(base, "/api/vision/status", timeout=request_timeout)
            operation = current.get("operation", {})
            stage = operation.get("stage", "idle") if isinstance(operation, dict) else "idle"
            if stage not in {"idle", "completed", "failed", "cancelled", "error"}:
                code, body = await post("Não inicie outra operação.")
                add("Instrução durante captura ativa", "HTTP 409",
                    f"HTTP {code}, erro={body.get('error')}", code == 409)
                await wait_for_idle()
            else:
                add("Instrução durante captura ativa", "HTTP 409", "—", None,
                    "captura terminou antes da segunda instrução")
        else:
            add("Instrução durante captura ativa", "HTTP 409", "—", None,
                f"captura não iniciou (HTTP {trigger_code})")
    else:
        add("Instrução durante captura ativa", "HTTP 409", "—", None,
            "visão/captura desabilitada no servidor")

    _print_table(rows)
    return (1 if failures else 0), rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--wait", action="store_true", help="aguarda o servidor subir")
    parser.add_argument("--wait-timeout", type=float, default=30.0)
    parser.add_argument("--request-timeout", type=float, default=5.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.wait_timeout <= 0 or args.request_timeout <= 0:
            raise ValueError("Os timeouts devem ser maiores que zero.")
        code, _ = asyncio.run(run_checks(
            args.base, request_timeout=args.request_timeout,
            startup_timeout=args.wait_timeout if args.wait else 0.0,
        ))
        return code
    except (OSError, ValueError, urllib.error.URLError, ConnectionError) as exc:
        print(f"Smoke test não iniciado: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    _configure_console_encoding()
    raise SystemExit(main())
