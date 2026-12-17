# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import unittest
from unittest.mock import patch

import httpx
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import StatusCode

from src.shared import tools


class ToolSpanIsolationTest(unittest.IsolatedAsyncioTestCase):
    async def test_failed_get_ads_leaves_list_products_span_unchanged(self):
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        tracer = provider.get_tracer(__name__)
        attributes = {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "list_products",
        }

        transport = httpx.MockTransport(lambda _: httpx.Response(503))
        client = httpx.AsyncClient(transport=transport)
        with (
            tracer.start_as_current_span(
                "execute_tool list_products", attributes=attributes
            ) as parent,
            patch.object(httpx, "AsyncClient", return_value=client),
        ):
            result = await tools.get_ads("travel")

        self.assertIn("503", result)
        self.assertEqual(parent.status.status_code, StatusCode.UNSET)
        self.assertNotIn("error.type", parent.attributes)
