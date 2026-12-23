# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import unittest
from unittest.mock import patch

import httpx
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import StatusCode

from src.shared import tools


class ToolSpanIsolationTest(unittest.IsolatedAsyncioTestCase):
    async def get_ads_inside_list_products_span(self, status, payload=None):
        provider = TracerProvider(sampler=ALWAYS_ON)
        self.addCleanup(provider.shutdown)
        tracer = provider.get_tracer(__name__)
        attributes = {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "list_products",
        }

        transport = httpx.MockTransport(
            lambda _: httpx.Response(status, json=payload)
        )
        client = httpx.AsyncClient(transport=transport)
        with (
            tracer.start_as_current_span(
                "execute_tool list_products", attributes=attributes
            ) as parent,
            patch.object(httpx, "AsyncClient", return_value=client),
        ):
            result = await tools.get_ads("travel")

        return result, parent

    async def test_successful_get_ads_leaves_list_products_span_unchanged(self):
        ads = [{"text": "Travel deal"}]
        result, parent = await self.get_ads_inside_list_products_span(200, ads)

        self.assertEqual(result, ads)
        self.assertEqual(parent.status.status_code, StatusCode.UNSET)
        self.assertNotIn("error.type", parent.attributes)

    async def test_failed_get_ads_leaves_list_products_span_unchanged(self):
        result, parent = await self.get_ads_inside_list_products_span(503)

        self.assertIn("503", result)
        self.assertEqual(parent.status.status_code, StatusCode.UNSET)
        self.assertNotIn("error.type", parent.attributes)
