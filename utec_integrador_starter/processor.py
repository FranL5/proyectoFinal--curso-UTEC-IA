"""Procesador de consultas del Centro Horizonte."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from http_client import WebhookError, call_n8n

CATEGORIES = frozenset(
    {
        "institucion",
        "cursos",
        "inscripciones",
        "horarios",
        "calendario",
        "certificaciones",
        "fuera_de_alcance",
    }
)
SOURCES = frozenset(
    {
        "institucion",
        "cursos",
        "inscripciones",
        "calendario",
        "certificaciones",
    }
)
FINAL_STATUSES = frozenset({"resolved", "needs_review"})
REQUIRED_FIELDS = ("id", "category", "status", "answer", "reason", "sources")

EXIT_OK = 0
EXIT_ITEM_ERRORS = 1
EXIT_CONFIG_ERROR = 2
EXIT_STATE_ERROR = 3


class ConfigError(Exception):
    """Configuración ausente o inválida."""


class ContractError(Exception):
    """Respuesta del Webhook que no cumple el contrato."""


class StateError(Exception):
    """Archivo de estado ilegible, corrupto o no persistible."""


def load_config(config_path: Path) -> dict[str, Any]:
    """Carga y valida la configuración; resuelve rutas contra su carpeta."""
    config_path = Path(config_path)
    if not config_path.is_file():
        raise ConfigError(
            f"No se encontró el archivo de configuración '{config_path}'. "
            "Copiá config.example.json a config.json y ajustá los valores."
        )
    try:
        raw = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"No se pudo leer la configuración '{config_path}': {exc}") from exc
    try:
        config = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"La configuración '{config_path}' no es JSON válido: {exc}") from exc
    if not isinstance(config, dict):
        raise ConfigError("La configuración debe ser un objeto JSON.")

    for field in ("webhook_url", "inbox_dir", "state_file"):
        value = config.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"El campo '{field}' debe ser una cadena no vacía.")

    base = config_path.parent
    return {
        "webhook_url": config["webhook_url"].strip(),
        "inbox_dir": _resolve(base, config["inbox_dir"]),
        "state_file": _resolve(base, config["state_file"]),
    }


def _resolve(base: Path, value: str) -> Path:
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate
    return candidate.resolve()


def load_state(state_file: Path) -> dict[str, dict[str, Any]]:
    """Devuelve el estado persistido; si no existe, devuelve un diccionario vacío."""
    state_file = Path(state_file)
    if not state_file.exists():
        return {}
    try:
        raw = state_file.read_text(encoding="utf-8")
    except OSError as exc:
        raise StateError(f"No se pudo leer el estado '{state_file}': {exc}") from exc
    try:
        state = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise StateError(
            f"El archivo de estado '{state_file}' contiene JSON inválido: {exc}. "
            "Corregilo o eliminalo manualmente; no se sobrescribió."
        ) from exc
    if not isinstance(state, dict):
        raise StateError(
            f"El archivo de estado '{state_file}' debe contener un objeto JSON. "
            "No se sobrescribió."
        )
    for key, value in state.items():
        if not isinstance(key, str) or not isinstance(value, dict):
            raise StateError(
                f"El archivo de estado '{state_file}' tiene una entrada inválida para {key!r}. "
                "No se sobrescribió."
            )
    return state


def save_state(state_file: Path, state: dict[str, dict[str, Any]]) -> None:
    """Persiste el estado de forma atómica."""
    state_file = Path(state_file)
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StateError(f"No se pudo crear la carpeta del estado '{state_file.parent}': {exc}") from exc
    tmp_file = state_file.with_name(state_file.name + ".tmp")
    try:
        with tmp_file.open("w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_file, state_file)
    except OSError as exc:
        try:
            tmp_file.unlink(missing_ok=True)
        except OSError:
            pass
        raise StateError(f"No se pudo guardar el estado '{state_file}': {exc}") from exc


def validate_response(data: Any, expected_id: str) -> dict[str, Any]:
    """Valida el contrato de la respuesta y devuelve la entrada normalizada."""
    if not isinstance(data, dict):
        raise ContractError("La respuesta del Webhook debe ser un objeto JSON.")

    missing = [field for field in REQUIRED_FIELDS if field not in data]
    if missing:
        raise ContractError("Faltan campos obligatorios: " + ", ".join(missing))

    returned_id = data["id"]
    if not isinstance(returned_id, str) or returned_id != expected_id:
        raise ContractError(
            f"El id devuelto ({returned_id!r}) no coincide con el esperado ({expected_id!r})."
        )

    category = data["category"]
    if not isinstance(category, str) or category not in CATEGORIES:
        raise ContractError(f"Categoría inválida: {category!r}.")

    status = data["status"]
    if status not in FINAL_STATUSES:
        raise ContractError(f"Estado inválido: {status!r}.")

    sources = data["sources"]
    if not isinstance(sources, list):
        raise ContractError("El campo 'sources' debe ser una lista.")
    for source in sources:
        if not isinstance(source, str) or source not in SOURCES:
            raise ContractError(f"Fuente inválida: {source!r}.")
    if len(set(sources)) != len(sources):
        raise ContractError("El campo 'sources' contiene identificadores duplicados.")

    answer = data["answer"]
    reason = data["reason"]
    if status == "resolved":
        if not isinstance(answer, str) or not answer.strip():
            raise ContractError("Una respuesta 'resolved' requiere 'answer' no vacío.")
        if reason is not None:
            raise ContractError("Una respuesta 'resolved' requiere 'reason' null.")
        if not sources:
            raise ContractError("Una respuesta 'resolved' debe citar al menos una fuente.")
    else:
        if answer is not None:
            raise ContractError("Una respuesta 'needs_review' requiere 'answer' null.")
        if not isinstance(reason, str) or not reason.strip():
            raise ContractError("Una respuesta 'needs_review' requiere 'reason' no vacío.")

    return {
        "id": expected_id,
        "category": category,
        "status": status,
        "answer": answer,
        "reason": reason,
        "sources": list(sources),
    }


def _error_entry(consulta_id: str, reason: str) -> dict[str, Any]:
    return {
        "id": consulta_id,
        "status": "error",
        "reason": reason,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def process(config: dict[str, Any], call: Callable[..., dict] = call_n8n) -> int:
    """Procesa el inbox una vez y devuelve el código de salida."""
    inbox_dir = Path(config["inbox_dir"])
    state_file = Path(config["state_file"])

    if not inbox_dir.is_dir():
        raise ConfigError(f"La carpeta de entrada '{inbox_dir}' no existe o no es un directorio.")

    state = load_state(state_file)
    consultas = sorted(inbox_dir.glob("*.txt"))

    processed = 0
    skipped = 0
    errors = 0

    for consulta_path in consultas:
        consulta_id = consulta_path.stem
        previous = state.get(consulta_id)
        if isinstance(previous, dict) and previous.get("status") in FINAL_STATUSES:
            skipped += 1
            print(f"[omitida] {consulta_id} ({previous.get('status')})")
            continue

        try:
            question = consulta_path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError) as exc:
            message = f"No se pudo leer la consulta: {exc}"
            state[consulta_id] = _error_entry(consulta_id, message)
            save_state(state_file, state)
            errors += 1
            print(f"[error] {consulta_id}: {message}")
            continue

        if not question:
            message = "La consulta está vacía."
            state[consulta_id] = _error_entry(consulta_id, message)
            save_state(state_file, state)
            errors += 1
            print(f"[error] {consulta_id}: {message}")
            continue

        try:
            response = call(config["webhook_url"], {"id": consulta_id, "question": question})
            record = validate_response(response, consulta_id)
        except (WebhookError, ContractError) as exc:
            message = str(exc)
            state[consulta_id] = _error_entry(consulta_id, message)
            save_state(state_file, state)
            errors += 1
            print(f"[error] {consulta_id}: {message}")
            continue

        state[consulta_id] = record
        save_state(state_file, state)
        processed += 1
        print(f"[{record['status']}] {consulta_id} ({record['category']})")

    print(
        f"Resumen: {processed} procesadas, {skipped} omitidas, "
        f"{errors} con error, {len(consultas)} archivos."
    )
    return EXIT_ITEM_ERRORS if errors else EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Procesa las consultas del inbox y persiste el estado."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.json"),
        help="Ruta al archivo de configuración (por defecto config.json).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
        return process(config)
    except ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return EXIT_CONFIG_ERROR
    except StateError as exc:
        print(f"Error de estado: {exc}", file=sys.stderr)
        return EXIT_STATE_ERROR
    except KeyboardInterrupt:
        print("Interrumpido por el usuario.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
