# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Agent-specific telemetry assertions.

These tests supplement the parametrised trace/metric/log checks in
test_traces.py / test_metrics.py / test_logs.py.  They only run when
TEST_SCOPE=agentic and verify telemetry that is unique to the agentic
service graph (e.g. the LangGraph workflow span emitted by Traceloop).
"""

import os

import pytest
import requests

from conftest import FRONTEND_PROXY_URL, jaeger_resource_spans, poll_until

TEST_SCOPE = os.environ.get("TEST_SCOPE", "minimal")


def _find_span_by_name(resource_spans, name_fragment: str) -> bool:
    """Return True if any v3 OTLP span's name contains *name_fragment*."""
    for rs in resource_spans:
        for scope_spans in rs.get("scopeSpans", []):
            for span in scope_spans.get("spans", []):
                if name_fragment in span.get("name", ""):
                    return True
    return False


def _span_attribute(span, key: str):
    """Return the string value of a span attribute, or None."""
    for attr in span.get("attributes", []):
        if attr.get("key") == key:
            return attr.get("value", {}).get("stringValue")
    return None


def _iter_spans(resource_spans):
    for rs in resource_spans:
        for scope_spans in rs.get("scopeSpans", []):
            yield from scope_spans.get("spans", [])


@pytest.mark.skipif(TEST_SCOPE != "agentic", reason="agentic scope only")
def test_agent_has_workflow_span(jaeger_url):
    """Verify the Traceloop @workflow decorator emits an
    'astronomy_shop_agent_workflow' span that reaches Jaeger."""

    def check():
        resource_spans = jaeger_resource_spans(jaeger_url, "agent", num_traces=20)
        return _find_span_by_name(resource_spans, "astronomy_shop_agent_workflow")

    poll_until(
        check,
        "span containing 'astronomy_shop_agent_workflow' in Jaeger for service 'agent'",
    )


@pytest.mark.skipif(TEST_SCOPE != "agentic", reason="agentic scope only")
def test_invoke_agent_span_has_application_agent_name(jaeger_url):
    """Verify the LangGraph 'invoke_agent' span reports the application agent
    name in gen_ai.agent.name instead of the LangGraph framework default."""

    def check():
        resource_spans = jaeger_resource_spans(jaeger_url, "agent", num_traces=50)
        return any(
            span.get("name", "").startswith("invoke_agent")
            and _span_attribute(span, "gen_ai.agent.name") == "astronomy_shop_agent"
            for span in _iter_spans(resource_spans)
        )

    poll_until(
        check,
        "invoke_agent span with gen_ai.agent.name='astronomy_shop_agent' "
        "in Jaeger for service 'agent'",
    )


@pytest.mark.skipif(TEST_SCOPE != "agentic", reason="agentic scope only")
def test_storefront_assistant_route(jaeger_url):
    """POST /api/assistant through the frontend proxy and verify the frontend
    emits a span for the route."""

    resp = requests.post(
        f"{FRONTEND_PROXY_URL}/api/assistant",
        json={
            "message": "Show all available products in the store.",
            "history": [],
        },
        timeout=60,
    )
    assert resp.status_code == 200, (
        f"Expected 200 from /api/assistant, got {resp.status_code}: "
        f"{resp.text[:300]}"
    )
    data = resp.json()
    assert "reply" in data and data["reply"].strip(), (
        f"Expected a non-empty 'reply' field, got: {data}"
    )

    def check():
        resource_spans = jaeger_resource_spans(
            jaeger_url, "frontend", num_traces=20
        )
        return _find_span_by_name(resource_spans, "/api/assistant")

    poll_until(
        check,
        "span containing '/api/assistant' in Jaeger for service 'frontend'",
    )
