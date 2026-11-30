#!/usr/bin/env python3
"""Valida frases coletadas e acrescenta somente novas amostras ao split test."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import VisionConfig  # noqa: E402

ALLOWED_CLASSES = set(VisionConfig().allowed_classes)
REQUIRED_FIELDS = {"text", "expected_class", "expected_clarification", "category", "author", "notes"}
SECRET_PATTERNS = (
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"(?i)\bBearer\s+[^\s,;]+"),
)


def _configure_console_encoding() -> None:
    """Usa UTF-8 no terminal para preservar acentos no Windows."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def _normalise_text(text: str) -> str:
    return " ".join(text.split())


def _parse_bool(value: Any, index: int) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "1", "sim", "yes"}:
            return True
        if normalized in {"false", "0", "não", "nao", "no"}:
            return False
    raise ValueError(f"expected_clarification inválido no registro {index}.")


def _load_input(path: Path) -> list[dict[str, Any]]:
    if path.suffix.casefold() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = data.get("phrases", data.get("samples"))
    if not isinstance(data, list):
        raise ValueError("O arquivo deve conter uma lista de frases.")
    return data


def _validate_row(row: Any, index: int, default_author: str | None) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError(f"Registro {index} não é um objeto.")
    if row.get("example") is True:
        return {"example": True}
    configured_key = os.getenv("GEMINI_API_KEY", "").strip()
    serialized_row = json.dumps(row, ensure_ascii=False)
    if configured_key and configured_key in serialized_row:
        raise ValueError(f"Possível segredo em algum campo do registro {index}; remova-o antes da importação.")
    if any(pattern.search(serialized_row) for pattern in SECRET_PATTERNS):
        raise ValueError(f"Possível segredo em algum campo do registro {index}; remova-o antes da importação.")
    available = set(row) | ({"author"} if default_author else set())
    if REQUIRED_FIELDS - available:
        raise ValueError(f"Registro {index} sem campos obrigatórios.")
    text = row.get("text")
    if not isinstance(text, str) or not _normalise_text(text):
        raise ValueError(f"Texto inválido no registro {index}.")
    normalized_text = _normalise_text(text)
    if any(pattern.search(normalized_text) for pattern in SECRET_PATTERNS):
        raise ValueError(f"Possível segredo no texto do registro {index}; remova-o antes da importação.")

    expected_class = row.get("expected_class")
    if isinstance(expected_class, str) and expected_class.strip().casefold() in {"", "null", "none"}:
        expected_class = None
    if expected_class is not None and (
        not isinstance(expected_class, str) or expected_class not in ALLOWED_CLASSES
    ):
        raise ValueError(f"Classe esperada inválida no registro {index}.")
    expected_clarification = _parse_bool(row.get("expected_clarification"), index)
    if expected_clarification != (expected_class is None):
        raise ValueError(f"Classe e esclarecimento inconsistentes no registro {index}.")

    category = row.get("category")
    author = row.get("author") or default_author
    notes = row.get("notes", "")
    if not isinstance(category, str) or not category.strip():
        raise ValueError(f"Categoria inválida no registro {index}.")
    if not isinstance(author, str) or not author.strip():
        raise ValueError(f"Autor inválido no registro {index}; use --author ou preencha a coluna.")
    if not isinstance(notes, str):
        raise ValueError(f"Observações inválidas no registro {index}.")
    return {
        "text": normalized_text,
        "expected_class": expected_class,
        "expected_clarification": expected_clarification,
        "category": category.strip(),
        "split": "test",
        "revisar": True,
        "author": author.strip(),
        "notes": notes.strip(),
    }


def import_samples(input_path: Path, dataset_path: Path,
                   default_author: str | None = None) -> tuple[int, int, int]:
    incoming = _load_input(input_path)
    existing = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(existing, list):
        raise ValueError("O dataset atual deve ser uma lista JSON.")
    seen = {
        _normalise_text(item.get("text", "")).casefold()
        for item in existing
        if isinstance(item, dict) and isinstance(item.get("text"), str)
    }
    duplicates = examples = 0
    validated = []
    for index, row in enumerate(incoming, start=1):
        record = _validate_row(row, index, default_author)
        if record.get("example") is True:
            examples += 1
            continue
        key = record["text"].casefold()
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        validated.append(record)
    if validated:
        existing.extend(validated)
        dataset_path.write_text(json.dumps(existing, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    return len(validated), duplicates, examples


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="arquivo JSON ou CSV recebido do grupo")
    parser.add_argument("--dataset", type=Path, default=ROOT / "datasets/nl_commands.json")
    parser.add_argument("--author", help="autor padrão para linhas sem esse campo")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        added, duplicates, examples = import_samples(args.input, args.dataset, args.author)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Importação recusada: {exc}", file=sys.stderr)
        return 1
    print(f"Incluídas no split test: {added}; duplicadas ignoradas: {duplicates}; exemplos ignorados: {examples}.")
    print("As frases existentes e o mapa de sinônimos não foram alterados.")
    return 0


if __name__ == "__main__":
    _configure_console_encoding()
    raise SystemExit(main())
