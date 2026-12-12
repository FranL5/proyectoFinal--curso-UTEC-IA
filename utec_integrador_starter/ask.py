"""Consulta ad-hoc al Webhook de n8n."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import processor
from http_client import WebhookError, call_n8n

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CONFIG = 2

EXIT_WORDS = {"salir", "exit", "quit", "q"}


def resolve_config_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    default = SCRIPT_DIR / "config.json"
    if default.is_file():
        return default
    return SCRIPT_DIR / "config.example.json"


def new_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    return f"ask_{stamp}"


def print_result(question: str, record: dict) -> None:
    print()
    print(f"Pregunta:   {question}")
    print(f"id:         {record['id']}")
    print(f"Estado:     {record['status']}")
    print(f"Categoría:  {record['category']}")
    if record["status"] == "resolved":
        print(f"Respuesta:  {record['answer']}")
    else:
        print(f"Motivo:     {record['reason']}")
    sources = ", ".join(record["sources"]) if record["sources"] else "(ninguna)"
    print(f"Fuentes:    {sources}")
    print()


def ask_once(webhook_url: str, question: str) -> int:
    question = question.strip()
    if not question:
        print("La pregunta está vacía.", file=sys.stderr)
        return EXIT_ERROR
    consulta_id = new_id()
    try:
        response = call_n8n(webhook_url, {"id": consulta_id, "question": question})
        record = processor.validate_response(response, consulta_id)
    except (WebhookError, processor.ContractError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print_result(question, record)
    return EXIT_OK


def interactive(webhook_url: str) -> int:
    print("Consulta al Centro Horizonte. Escribí 'salir' para terminar.\n")
    while True:
        try:
            question = input("Pregunta: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return EXIT_OK
        if question.strip().lower() in EXIT_WORDS:
            return EXIT_OK
        if not question.strip():
            continue
        ask_once(webhook_url, question)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Hace una consulta ad-hoc al Webhook de n8n."
    )
    parser.add_argument(
        "question",
        nargs="?",
        help="Pregunta a enviar. Si se omite, abre el modo interactivo.",
    )
    parser.add_argument("--config", help="Ruta al archivo de configuración.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config_path = resolve_config_path(args.config)
    try:
        config = processor.load_config(config_path)
    except processor.ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    if args.question is not None:
        return ask_once(config["webhook_url"], args.question)
    return interactive(config["webhook_url"])


if __name__ == "__main__":
    raise SystemExit(main())
