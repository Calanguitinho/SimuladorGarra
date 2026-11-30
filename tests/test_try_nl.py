"""Testes da interface REPL sem rede e sem servidor de movimento."""
from __future__ import annotations

from scripts import try_nl


def _run(monkeypatch, lines, fake_interpret):
    output = []
    inputs = iter(lines)
    monkeypatch.setattr(try_nl, "interpret", fake_interpret)

    def input_fn(prompt):
        output.append(prompt)
        return next(inputs)

    try_nl.main(["--mode", "keyword"], input_fn=input_fn)
    return "\n".join(output)


def test_valid_phrase_calls_interpret(monkeypatch, capsys):
    calls = []

    def fake(text, classes):
        calls.append((text, classes))
        return {"intent": "fetch", "class_name": "dental_tool", "confidence": 0.9,
                "needs_clarification": False, "clarification": None, "source": "keyword"}

    _run(monkeypatch, ["Pegue o instrumento dental", ":quit"], fake)
    assert calls[0][0] == "Pegue o instrumento dental"
    assert "class_name: dental_tool" in capsys.readouterr().out


def test_ambiguous_phrase_shows_clarification(monkeypatch, capsys):
    def fake(_text, _classes):
        return {"intent": "unknown", "class_name": None, "confidence": 0.0,
                "needs_clarification": True, "clarification": "Qual ferramenta?", "source": "keyword"}

    _run(monkeypatch, ["pegue uma coisa", ":quit"], fake)
    assert "needs_clarification: True" in capsys.readouterr().out


def test_empty_phrase_reaches_interpret(monkeypatch, capsys):
    calls = []

    def fake(text, _classes):
        calls.append(text)
        return {"intent": "unknown", "class_name": None, "confidence": 0.0,
                "needs_clarification": True, "clarification": "Envie uma frase.", "source": "keyword"}

    _run(monkeypatch, ["", ":quit"], fake)
    assert calls == [""]
    assert "Envie uma frase." in capsys.readouterr().out


def test_invalid_internal_command_skips_interpret(monkeypatch, capsys):
    def fail(*_args):
        raise AssertionError("comando interno não deve interpretar uma frase")

    _run(monkeypatch, [":mode rede", ":quit"], fail)
    assert "Comando inválido" in capsys.readouterr().out
