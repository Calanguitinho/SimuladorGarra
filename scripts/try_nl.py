#!/usr/bin/env python3
"""Testa frases manualmente sem iniciar o servidor nem mover a garra."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Callable, Iterator

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import VisionConfig  # noqa: E402
from backend.nl_interpreter import interpret  # noqa: E402

ALLOWED_CLASSES = tuple(VisionConfig().allowed_classes)
SENSITIVE_PATTERNS = (
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"(?i)\bBearer\s+[^\s,;]+"),
    re.compile(r"(?i)\b(token|secret|password|senha)\s*[:=]\s*[^\s,;]+"),
)


def _configure_console_encoding() -> None:
    """Usa UTF-8 no terminal para preservar acentos no Windows."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def _safe_text(text: str) -> str:
    """Mascara segredos conhecidos antes de mostrar ou guardar uma frase."""
    configured_key = os.getenv("GEMINI_API_KEY", "").strip()
    if configured_key:
        text = text.replace(configured_key, "[REDACTED]")
    for pattern in SENSITIVE_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


@contextmanager
def _without_api_key() -> Iterator[None]:
    """Força o interpretador compartilhado a usar palavras-chave nesta chamada."""
    key = os.environ.pop("GEMINI_API_KEY", None)
    try:
        yield
    finally:
        if key is not None:
            os.environ["GEMINI_API_KEY"] = key


def _interpret(text: str, mode: str) -> tuple[dict, float]:
    started = time.perf_counter()
    if mode == "keyword":
        with _without_api_key():
            result = interpret(text, ALLOWED_CLASSES)
    else:
        result = interpret(text, ALLOWED_CLASSES)
    return result, (time.perf_counter() - started) * 1000


def _print_result(text: str, result: dict, latency_ms: float, mode: str) -> dict:
    fallback = mode == "gemini" and result.get("source") != "gemini"
    if fallback:
        reason = result.get("fallback_reason")
        if not reason and not os.getenv("GEMINI_API_KEY", "").strip():
            reason = "GEMINI_API_KEY ausente"
        if not reason:
            reason = "interpretador retornou fonte keyword sem diagnóstico específico"
        fallback_text = f"sim — motivo: {reason}"
    else:
        fallback_text = "não"

    print(f"Frase: {_safe_text(text)}")
    print(f"intent: {result.get('intent')}")
    print(f"class_name: {result.get('class_name')}")
    print(f"confidence: {result.get('confidence')}")
    print(f"needs_clarification: {result.get('needs_clarification')}")
    print(f"clarification: {_safe_text(result.get('clarification') or '') or '—'}")
    print(f"source: {result.get('source')}")
    print(f"latência: {latency_ms:.2f} ms")
    print(f"fallback: {fallback_text}")
    return {
        "text": _safe_text(text),
        "result": result,
        "mode": mode,
        "expected_class": None,
        "expected_clarification": None,
    }


def _save_record(record: dict, input_fn: Callable[[str], str]) -> None:
    label = input_fn("Rótulo esperado (classe, esclarecer ou recusar): ").strip()
    if label in ALLOWED_CLASSES:
        expected_class, expected_clarification = label, False
    elif label.casefold() in {"esclarecer", "recusar"}:
        expected_class, expected_clarification = None, True
    else:
        print("Rótulo inválido; use uma classe permitida, esclarecer ou recusar.")
        return

    record["expected_class"] = expected_class
    record["expected_clarification"] = expected_clarification
    path = ROOT / "artifacts" / "manual_nl_session.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "text": record["text"],
        "expected_class": expected_class,
        "expected_clarification": expected_clarification,
        "category": "manual",
        "author": "manual",
        "notes": "",
        "prediction": {
            "class_name": record["result"].get("class_name"),
            "needs_clarification": record["result"].get("needs_clarification"),
            "source": record["result"].get("source"),
        },
    }
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
    print(f"Anotação salva em {path.relative_to(ROOT)}.")


def _print_report(records: list[dict]) -> None:
    labeled = [row for row in records if row["expected_clarification"] is not None]
    if not labeled:
        print("A sessão ainda não tem frases rotuladas com :save.")
        return
    correct = sum(
        row["result"].get("class_name") == row["expected_class"]
        and row["result"].get("needs_clarification") == row["expected_clarification"]
        for row in labeled
    )
    print(f"Acertos: {correct}/{len(labeled)}; erros: {len(labeled) - correct}.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("keyword", "gemini", "auto"), default="auto")
    return parser


def main(
    argv: list[str] | None = None,
    *,
    input_fn: Callable[[str], str] | None = None,
) -> int:
    args = build_parser().parse_args(argv)
    input_fn = input_fn or input
    mode = args.mode
    if mode == "auto":
        mode = "gemini" if os.getenv("GEMINI_API_KEY", "").strip() else "keyword"
    print(f"Modo: {mode}. Classes permitidas: {', '.join(ALLOWED_CLASSES)}. Use :quit para sair.")
    records: list[dict] = []
    last_record: dict | None = None

    while True:
        try:
            line = input_fn("NL> ")
        except (EOFError, KeyboardInterrupt):
            print("Encerrando sessão.")
            return 0
        command = line.strip()
        if command == ":quit":
            return 0
        if command.startswith(":"):
            parts = command.split()
            if parts == [":classes"]:
                print("Classes permitidas: " + ", ".join(ALLOWED_CLASSES))
            elif parts == [":report"]:
                _print_report(records)
            elif parts == [":save"]:
                if last_record is None:
                    print("Ainda não há frase para salvar.")
                else:
                    _save_record(last_record, input_fn)
            elif len(parts) == 2 and parts[0] == ":mode" and parts[1] in {"keyword", "gemini"}:
                mode = parts[1]
                if mode == "gemini" and not os.getenv("GEMINI_API_KEY", "").strip():
                    print("Modo gemini selecionado; sem GEMINI_API_KEY, o interpretador usará keyword.")
                else:
                    print(f"Modo: {mode}.")
            else:
                print("Comando inválido. Use :mode keyword|gemini, :classes, :save, :report ou :quit.")
            continue

        try:
            configured_key = os.getenv("GEMINI_API_KEY", "").strip()
            if configured_key and configured_key in line:
                print("Frase omitida porque contém o valor configurado como GEMINI_API_KEY.")
                last_record = None
                continue
            result, latency_ms = _interpret(line, mode)
        except Exception as exc:  # Não imprimir mensagens que possam conter dados sensíveis.
            print(f"Falha segura ao interpretar ({type(exc).__name__}); a frase não foi registrada.")
            continue
        last_record = _print_result(line, result, latency_ms, mode)
        records.append(last_record)


if __name__ == "__main__":
    _configure_console_encoding()
    raise SystemExit(main())
