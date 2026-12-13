"""Ejecuta el protocolo de integración y evaluación sobre una copia aislada.

Permite reproducir en un solo comando (sin alterar inbox/ ni data/state.json):
1. Corrida de las 12 consultas públicas (consulta_001 a consulta_012).
2. Re-ejecución sobre las mismas 12 consultas (comprobación de idempotencia).
3. Incorporación incremental de consultas adicionales (consulta_013+) sin reprocesar las finalizadas.
4. Tabla Markdown lista para volcar en docs/pruebas.md (y guardado opcional del estado JSON).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import processor

PUBLIC_IDS = tuple(f"consulta_{i:03d}" for i in range(1, 13))


def resolve_config_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    default = SCRIPT_DIR / "config.json"
    if default.is_file():
        return default
    return SCRIPT_DIR / "config.example.json"


def _escape_md(value: str | None) -> str:
    if not value:
        return "—"
    return " ".join(value.replace("|", "\\|").split())


def format_markdown_table(state: dict[str, dict[str, Any]]) -> str:
    lines = [
        "| ID | Estado | Categoría | Fuentes | Respuesta o motivo |",
        "|---|---|---|---|---|",
    ]
    for consulta_id in sorted(state):
        entry = state[consulta_id]
        status = entry.get("status", "error")
        category = entry.get("category", "—")
        sources = json.dumps(entry.get("sources", []), ensure_ascii=False) if "sources" in entry else "—"
        detail = entry.get("answer") if status == "resolved" else entry.get("reason")
        lines.append(
            f"| `{consulta_id}` | `{status}` | `{category}` | `{sources}` | {_escape_md(detail)} |"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ejecuta el protocolo de integración y pruebas sobre una copia aislada."
    )
    parser.add_argument(
        "--config",
        help="Ruta al archivo de configuración (por defecto config.json o config.example.json).",
    )
    parser.add_argument(
        "--only-public",
        action="store_true",
        help="Ejecuta únicamente las 12 consultas públicas (útil para comparar antes/después).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Ruta opcional donde guardar una copia del state.json resultante (ej. data/eval_despues.json).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config_path = resolve_config_path(args.config)
    try:
        base_config = processor.load_config(config_path)
    except processor.ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return processor.EXIT_CONFIG_ERROR

    source_inbox = Path(base_config["inbox_dir"])
    if not source_inbox.is_dir():
        print(f"Error de configuración: no existe '{source_inbox}'.", file=sys.stderr)
        return processor.EXIT_CONFIG_ERROR

    all_files = sorted(source_inbox.glob("*.txt"))
    public_files = [p for p in all_files if p.stem in PUBLIC_IDS]
    extra_files = [p for p in all_files if p.stem not in PUBLIC_IDS]

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = Path(tmp_dir)
        tmp_inbox = tmp_root / "inbox"
        tmp_inbox.mkdir()
        tmp_state = tmp_root / "state.json"

        eval_config = {
            "webhook_url": base_config["webhook_url"],
            "inbox_dir": tmp_inbox,
            "state_file": tmp_state,
        }

        for path in public_files:
            shutil.copy2(path, tmp_inbox / path.name)

        print(f"=== Paso 1: Corrida inicial ({len(public_files)} consultas públicas) ===")
        code1 = processor.process(eval_config)

        print("\n=== Paso 2: Re-ejecución sobre el mismo lote (persistencia / idempotencia) ===")
        code2 = processor.process(eval_config)

        code3 = processor.EXIT_OK
        if not args.only_public and extra_files:
            for path in extra_files:
                shutil.copy2(path, tmp_inbox / path.name)
            print(
                f"\n=== Paso 3: Incorporación incremental (+{len(extra_files)} consultas adicionales) ==="
            )
            code3 = processor.process(eval_config)

        state = processor.load_state(tmp_state)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tmp_state, args.output)
            print(f"\nEstado guardado en: {args.output}")

        counts: dict[str, int] = {"resolved": 0, "needs_review": 0, "error": 0}
        for entry in state.values():
            st = entry.get("status", "error")
            counts[st] = counts.get(st, 0) + 1

        print(
            f"\n=== Conteo final ({len(state)} consultas) ===\n"
            f"resolved: {counts['resolved']} | needs_review: {counts['needs_review']} | error: {counts['error']}\n"
        )
        print("=== Tabla Markdown para docs/pruebas.md ===")
        print(format_markdown_table(state))

    return processor.EXIT_ITEM_ERRORS if any(c != 0 for c in (code1, code2, code3)) else processor.EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
