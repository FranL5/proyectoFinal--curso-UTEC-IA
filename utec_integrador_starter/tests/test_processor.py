"""Pruebas del procesador con un Webhook simulado."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
for _path in (str(PROJECT_ROOT), str(TESTS_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import processor
import run_evaluation
from mock_webhook import MockWebhook


def resolved(consulta_id: str, **overrides: object) -> dict:
    body = {
        "id": consulta_id,
        "category": "cursos",
        "status": "resolved",
        "answer": "Programación Inicial es gratuito.",
        "reason": None,
        "sources": ["cursos"],
    }
    body.update(overrides)
    return body


def needs_review(consulta_id: str, **overrides: object) -> dict:
    body = {
        "id": consulta_id,
        "category": "cursos",
        "status": "needs_review",
        "answer": None,
        "reason": "Falta información publicada.",
        "sources": [],
    }
    body.update(overrides)
    return body


class ProcessorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()
        self.state_file = self.root / "data" / "state.json"
        self.config_path = self.root / "config.json"
        self.webhook = MockWebhook().start()
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(self.webhook.stop)

    def write_config(
        self,
        webhook_url: str | None = None,
        inbox_dir: str = "inbox",
        state_file: str = "data/state.json",
    ) -> Path:
        config = {
            "webhook_url": webhook_url or self.webhook.url,
            "inbox_dir": inbox_dir,
            "state_file": state_file,
        }
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        return self.config_path

    def add_consulta(self, consulta_id: str, text: str = "¿Consulta?") -> Path:
        path = self.inbox / f"{consulta_id}.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def write_state(self, state: object) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state), encoding="utf-8")

    def read_state(self) -> dict:
        return json.loads(self.state_file.read_text(encoding="utf-8"))

    def run_main(self) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = processor.main(["--config", str(self.config_path)])
        return code, out.getvalue(), err.getvalue()

    def assert_error(self, consulta_id: str, fragment: str | None = None) -> None:
        entry = self.read_state()[consulta_id]
        self.assertEqual(entry["status"], "error")
        self.assertTrue(entry["reason"])
        if fragment is not None:
            self.assertIn(fragment, entry["reason"])


class HappyPathTests(ProcessorTestCase):
    def test_resolved_is_processed_and_persisted(self) -> None:
        self.add_consulta("consulta_001", "  ¿Es gratuito?  ")
        self.write_config()
        self.webhook.enqueue(resolved("consulta_001"))

        code, out, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        entry = self.read_state()["consulta_001"]
        self.assertEqual(entry["status"], "resolved")
        self.assertEqual(entry["sources"], ["cursos"])
        self.assertEqual(
            self.webhook.requests,
            [{"id": "consulta_001", "question": "¿Es gratuito?"}],
        )
        self.assertIn("1 procesadas", out)

    def test_needs_review_is_processed_and_persisted(self) -> None:
        self.add_consulta("consulta_012")
        self.write_config()
        self.webhook.enqueue(needs_review("consulta_012"))

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        entry = self.read_state()["consulta_012"]
        self.assertEqual(entry["status"], "needs_review")
        self.assertIsNone(entry["answer"])
        self.assertTrue(entry["reason"])
        self.assertEqual(entry["sources"], [])

    def test_extra_fields_are_not_persisted(self) -> None:
        self.add_consulta("consulta_001")
        self.write_config()
        self.webhook.enqueue(resolved("consulta_001", extra="ignorado"))

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        entry = self.read_state()["consulta_001"]
        self.assertEqual(set(entry), set(processor.REQUIRED_FIELDS))

    def test_multiple_files_are_processed_in_order(self) -> None:
        self.add_consulta("consulta_002")
        self.add_consulta("consulta_001")
        self.write_config()
        self.webhook.enqueue(resolved("consulta_001"))
        self.webhook.enqueue(resolved("consulta_002"))

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        self.assertEqual(
            [request["id"] for request in self.webhook.requests],
            ["consulta_001", "consulta_002"],
        )


class StateTests(ProcessorTestCase):
    def test_final_statuses_are_not_reprocessed(self) -> None:
        self.add_consulta("consulta_001")
        self.write_state({"consulta_001": resolved("consulta_001")})
        before = self.state_file.read_text(encoding="utf-8")
        self.write_config()

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        self.assertEqual(self.webhook.requests, [])
        self.assertEqual(self.state_file.read_text(encoding="utf-8"), before)

    def test_error_entries_are_retried(self) -> None:
        self.add_consulta("consulta_001")
        self.write_state(
            {"consulta_001": {"id": "consulta_001", "status": "error", "reason": "previo"}}
        )
        self.write_config()
        self.webhook.enqueue(resolved("consulta_001"))

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        self.assertEqual(len(self.webhook.requests), 1)
        self.assertEqual(self.read_state()["consulta_001"]["status"], "resolved")

    def test_other_entries_are_preserved(self) -> None:
        self.add_consulta("consulta_001")
        previous = resolved("consulta_999")
        self.write_state({"consulta_999": previous})
        self.write_config()
        self.webhook.enqueue(resolved("consulta_001"))

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        state = self.read_state()
        self.assertEqual(state["consulta_999"], previous)
        self.assertEqual(state["consulta_001"]["status"], "resolved")

    def test_corrupt_state_aborts_without_overwriting(self) -> None:
        self.add_consulta("consulta_001")
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        corrupt = "{esto no es json"
        self.state_file.write_text(corrupt, encoding="utf-8")
        self.write_config()

        code, _, err = self.run_main()

        self.assertEqual(code, processor.EXIT_STATE_ERROR)
        self.assertIn("estado", err.lower())
        self.assertEqual(self.state_file.read_text(encoding="utf-8"), corrupt)
        self.assertEqual(self.webhook.requests, [])

    def test_state_that_is_not_an_object_is_rejected(self) -> None:
        self.add_consulta("consulta_001")
        self.write_state([])
        self.write_config()

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_STATE_ERROR)
        self.assertEqual(self.webhook.requests, [])

    def test_single_attempt_per_run(self) -> None:
        self.add_consulta("consulta_001")
        self.write_config()

        first, _, _ = self.run_main()
        second, _, _ = self.run_main()

        self.assertEqual(first, processor.EXIT_ITEM_ERRORS)
        self.assertEqual(second, processor.EXIT_ITEM_ERRORS)
        self.assertEqual(len(self.webhook.requests), 2)

    def test_new_consulta_processed_without_reprocessing_finalized(self) -> None:
        self.add_consulta("consulta_001")
        self.add_consulta("consulta_002")
        self.write_state(
            {
                "consulta_001": resolved("consulta_001"),
                "consulta_002": needs_review("consulta_002"),
            }
        )
        self.add_consulta("consulta_013", "Consulta nueva")
        self.write_config()
        self.webhook.enqueue(needs_review("consulta_013", category="institucion", sources=["institucion"]))

        code, out, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_OK)
        self.assertEqual([r["id"] for r in self.webhook.requests], ["consulta_013"])
        self.assertIn("1 procesadas, 2 omitidas, 0 con error", out)
        state = self.read_state()
        self.assertEqual(state["consulta_001"]["status"], "resolved")
        self.assertEqual(state["consulta_002"]["status"], "needs_review")
        self.assertEqual(state["consulta_013"]["status"], "needs_review")


class ContractTests(ProcessorTestCase):
    def _run_with(self, body: object) -> int:
        self.add_consulta("consulta_001")
        self.write_config()
        self.webhook.enqueue(body)
        code, _, _ = self.run_main()
        return code

    def test_invalid_category(self) -> None:
        code = self._run_with(resolved("consulta_001", category="otra"))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "Categoría inválida")

    def test_id_mismatch(self) -> None:
        code = self._run_with(resolved("consulta_999"))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "no coincide")

    def test_missing_fields(self) -> None:
        body = resolved("consulta_001")
        del body["reason"]
        code = self._run_with(body)
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "Faltan campos")

    def test_resolved_without_sources(self) -> None:
        code = self._run_with(resolved("consulta_001", sources=[]))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "al menos una fuente")

    def test_resolved_with_reason(self) -> None:
        code = self._run_with(resolved("consulta_001", reason="no debería"))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "reason")

    def test_needs_review_with_answer(self) -> None:
        code = self._run_with(needs_review("consulta_001", answer="no debería"))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "answer")

    def test_needs_review_without_reason(self) -> None:
        code = self._run_with(needs_review("consulta_001", reason=""))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "reason")

    def test_duplicate_sources(self) -> None:
        code = self._run_with(resolved("consulta_001", sources=["cursos", "cursos"]))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "duplicados")

    def test_invalid_source(self) -> None:
        code = self._run_with(resolved("consulta_001", sources=["horarios"]))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "Fuente inválida")

    def test_invalid_status(self) -> None:
        code = self._run_with(resolved("consulta_001", status="error"))
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "Estado inválido")

    def test_response_is_not_an_object(self) -> None:
        code = self._run_with([resolved("consulta_001")])
        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "objeto JSON")


class ErrorHandlingTests(ProcessorTestCase):
    def test_webhook_http_error_then_retry(self) -> None:
        self.add_consulta("consulta_001")
        self.write_config()
        self.webhook.enqueue({}, status=500)

        first, _, _ = self.run_main()
        self.assertEqual(first, processor.EXIT_ITEM_ERRORS)
        self.assert_error("consulta_001", "HTTP 500")

        self.webhook.enqueue(resolved("consulta_001"))
        second, _, _ = self.run_main()
        self.assertEqual(second, processor.EXIT_OK)
        self.assertEqual(self.read_state()["consulta_001"]["status"], "resolved")
        self.assertEqual(len(self.webhook.requests), 2)

    def test_empty_question_marks_error_without_calling_webhook(self) -> None:
        self.add_consulta("consulta_001", "   \n  ")
        self.write_config()

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        self.assertEqual(self.webhook.requests, [])
        self.assert_error("consulta_001", "vacía")

    def test_connection_refused_marks_error_and_preserves_state(self) -> None:
        self.add_consulta("consulta_001")
        self.add_consulta("consulta_002")
        self.write_state({"consulta_001": resolved("consulta_001")})
        closed_webhook = MockWebhook().start()
        closed_url = closed_webhook.url
        closed_webhook.stop()
        self.write_config(webhook_url=closed_url)

        code, _, _ = self.run_main()

        self.assertEqual(code, processor.EXIT_ITEM_ERRORS)
        state = self.read_state()
        self.assertEqual(state["consulta_001"]["status"], "resolved")
        self.assert_error("consulta_002", "No se pudo leer la respuesta del Webhook")


class ConfigTests(ProcessorTestCase):
    def test_missing_config_returns_config_error(self) -> None:
        self.add_consulta("consulta_001")

        code, _, err = self.run_main()

        self.assertEqual(code, processor.EXIT_CONFIG_ERROR)
        self.assertIn("config", err.lower())

    def test_missing_inbox_returns_config_error(self) -> None:
        self.write_config(inbox_dir="no_existe")

        code, _, err = self.run_main()

        self.assertEqual(code, processor.EXIT_CONFIG_ERROR)
        self.assertIn("no existe", err.lower())

    def test_empty_state_file_path_is_rejected(self) -> None:
        self.write_config(state_file="   ")

        code, _, err = self.run_main()

        self.assertEqual(code, processor.EXIT_CONFIG_ERROR)
        self.assertIn("state_file", err)


class EvaluationHelperTests(ProcessorTestCase):
    def test_run_evaluation_executes_public_idempotency_and_extra_queries(self) -> None:
        self.add_consulta("consulta_001", "¿Es gratuito?")
        self.add_consulta("consulta_012", "¿Cuánto dura el curso?")
        self.add_consulta("consulta_013", "Convenio empresarial")
        self.write_config()
        self.webhook.enqueue(resolved("consulta_001"))
        self.webhook.enqueue(needs_review("consulta_012", sources=["cursos"]))
        self.webhook.enqueue(
            needs_review("consulta_013", category="institucion", sources=["institucion"])
        )
        out_state = self.root / "eval_out.json"

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = run_evaluation.main(
                ["--config", str(self.config_path), "--output", str(out_state)]
            )

        self.assertEqual(code, processor.EXIT_OK)
        self.assertEqual(
            [r["id"] for r in self.webhook.requests],
            ["consulta_001", "consulta_012", "consulta_013"],
        )
        output = out.getvalue()
        self.assertIn("2 procesadas, 0 omitidas", output)
        self.assertIn("0 procesadas, 2 omitidas", output)
        self.assertIn("1 procesadas, 2 omitidas", output)
        self.assertTrue(out_state.is_file())


if __name__ == "__main__":
    unittest.main()
