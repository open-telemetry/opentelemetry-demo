# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import asyncio
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.chat_interface.telemetry import (  # noqa: E402
    exclude_startup_events_telemetry,
)

try:
    import fastapi.telemetry  # noqa: F401
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import (
        SimpleSpanProcessor,
        in_memory_span_exporter,
    )

    HAS_FASTAPI_TELEMETRY = True
except ImportError:
    HAS_FASTAPI_TELEMETRY = False


class ExcludeStartupEventsTelemetryTest(unittest.TestCase):
    def test_excludes_startup_events(self):
        self.assertTrue(
            exclude_startup_events_telemetry(
                {"type": "http", "path": "/gradio_api/startup-events"}
            )
        )

    def test_excludes_with_root_path_prefix(self):
        self.assertTrue(
            exclude_startup_events_telemetry(
                {"type": "http", "path": "/chatbot/gradio_api/startup-events"}
            )
        )

    def test_excludes_trailing_slash(self):
        self.assertTrue(
            exclude_startup_events_telemetry(
                {"type": "http", "path": "/gradio_api/startup-events/"}
            )
        )

    def test_does_not_exclude_other_http_requests(self):
        for path in (
            "/gradio_api/predict",
            "/gradio_api/queue/join",
            "/",
            "/chatbot/",
        ):
            self.assertFalse(
                exclude_startup_events_telemetry({"type": "http", "path": path}),
                path,
            )

    def test_does_not_exclude_websocket(self):
        self.assertFalse(
            exclude_startup_events_telemetry(
                {"type": "websocket", "path": "/gradio_api/startup-events"}
            )
        )

    def test_does_not_exclude_missing_path(self):
        self.assertFalse(exclude_startup_events_telemetry({"type": "http"}))


@unittest.skipUnless(HAS_FASTAPI_TELEMETRY, "requires FastAPI native telemetry")
class StartupEventsTraceIsolationTest(unittest.TestCase):
    """Reproduces issue #4106: a task spawned inside the /startup-events
    request handler inherits that request's span context, so work it
    performs later is parented to the startup trace."""

    QUERY_SPAN_NAME = "chatbot:POST"
    STARTUP_PATH = "/gradio_api/startup-events"

    def _make_app(self, telemetry):
        exporter = in_memory_span_exporter.InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        tracer = provider.get_tracer(__name__)
        app = FastAPI(telemetry={"tracer_provider": provider, **telemetry})

        @app.get(self.STARTUP_PATH)
        async def startup_events():
            queue: asyncio.Queue = asyncio.Queue()
            app.state.query_queue = queue

            async def dispatcher():
                while True:
                    await queue.get()
                    with tracer.start_as_current_span(self.QUERY_SPAN_NAME):
                        pass

            asyncio.get_running_loop().create_task(dispatcher())
            return {"ok": True}

        @app.post("/query")
        async def query():
            app.state.query_queue.put_nowait(None)
            return {"ok": True}

        return app, exporter

    def _spans_named(self, exporter, name):
        return [
            span for span in exporter.get_finished_spans() if span.name == name
        ]

    def _query_spans(self, exporter):
        return self._spans_named(exporter, self.QUERY_SPAN_NAME)

    def _startup_spans(self, exporter):
        return [
            span
            for span in exporter.get_finished_spans()
            if span.attributes
            and span.attributes.get("url.path") == self.STARTUP_PATH
        ]

    def _run_queries(self, telemetry, num_queries=3):
        app, exporter = self._make_app(telemetry)
        with TestClient(app) as client:
            client.get(self.STARTUP_PATH)
            for _ in range(num_queries):
                client.post("/query")
            # Wait for the dispatcher to emit all query spans.
            deadline = time.monotonic() + 5
            while len(self._query_spans(exporter)) < num_queries:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
        return exporter

    def test_tasks_spawned_in_request_inherit_its_context(self):
        # Documents the bug: without the exclude, every query span is
        # parented to the startup-events span and shares one trace ID.
        exporter = self._run_queries(telemetry={})
        spans = self._query_spans(exporter)
        self.assertEqual(len(spans), 3)
        startup_spans = self._startup_spans(exporter)
        self.assertTrue(startup_spans)
        startup_trace_ids = {
            span.context.trace_id for span in startup_spans
        }
        startup_span_ids = {
            span.context.span_id
            for span in exporter.get_finished_spans()
            if span.context.trace_id in startup_trace_ids
        }
        for span in spans:
            self.assertIsNotNone(span.parent)
            self.assertIn(span.parent.span_id, startup_span_ids)
            self.assertIn(span.context.trace_id, startup_trace_ids)
        self.assertEqual(len(startup_trace_ids), 1)
        self.assertEqual(
            {span.context.trace_id for span in spans}, startup_trace_ids
        )

    def test_exclude_keeps_queries_in_separate_traces(self):
        exporter = self._run_queries(
            telemetry={"exclude": exclude_startup_events_telemetry}
        )
        spans = self._query_spans(exporter)
        self.assertEqual(len(spans), 3)
        self.assertEqual(
            len({span.context.trace_id for span in spans}), 3
        )
        # Query spans must be trace roots, not children of startup-events.
        for span in spans:
            self.assertIsNone(span.parent)


if __name__ == "__main__":
    unittest.main()
