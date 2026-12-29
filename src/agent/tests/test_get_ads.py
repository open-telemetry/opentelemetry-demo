# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import unittest
from unittest.mock import patch

import httpx
from langchain.tools import tool
from opentelemetry.instrumentation.langchain import LangchainInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import StatusCode

from src.shared import tools


def ads_response(status, payload=None):
    transport = httpx.MockTransport(lambda _: httpx.Response(status, json=payload))
    client = httpx.AsyncClient(transport=transport)
    return patch.object(httpx, "AsyncClient", return_value=client)


class GetAdsTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.provider = TracerProvider(sampler=ALWAYS_ON)
        cls.addClassCleanup(cls.provider.shutdown)
        cls.exporter = InMemorySpanExporter()
        cls.provider.add_span_processor(SimpleSpanProcessor(cls.exporter))
        instrumentor = LangchainInstrumentor()
        instrumentor.instrument(tracer_provider=cls.provider)
        cls.addClassCleanup(instrumentor.uninstrument)

    async def invoke(self, status, payload):
        self.exporter.clear()
        with (
            ads_response(status, payload),
            patch.object(tools, "tool_call_counter") as counter,
        ):
            result = await tool(tools.get_ads).ainvoke({"category": "travel"})
        counter.add.assert_called_once_with(1, {"gen_ai.tool.name": "get_ads"})
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.attributes["gen_ai.operation.name"], "execute_tool")
        self.assertEqual(span.attributes["gen_ai.tool.name"], "get_ads")
        return result, span

    async def test_success(self):
        ads = [{"text": "Travel deal"}]
        result, span = await self.invoke(200, ads)
        self.assertEqual(result, ads)
        self.assertNotEqual(span.status.status_code, StatusCode.ERROR)
        self.assertNotIn("error.type", span.attributes)

    async def test_only_failed_request_marks_the_tool_span(self):
        message, failed = await self.invoke(503, None)
        self.assertIn("503", message)
        self.assertEqual(failed.status.status_code, StatusCode.ERROR)
        self.assertEqual(failed.attributes["error.type"], "HTTPStatusError")

        result, success = await self.invoke(200, message)
        self.assertEqual(result, message)
        self.assertNotEqual(success.status.status_code, StatusCode.ERROR)
        self.assertNotIn("error.type", success.attributes)

    async def test_direct_call_leaves_parent_span_unchanged(self):
        tracer = self.provider.get_tracer(__name__)
        with tracer.start_as_current_span("parent") as parent, ads_response(503):
            await tools.get_ads("travel")
        self.assertEqual(parent.status.status_code, StatusCode.UNSET)
        self.assertNotIn("error.type", parent.attributes)
