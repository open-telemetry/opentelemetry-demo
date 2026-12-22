#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for the agentic load generator flag and prompts fixture.

These tests stub out the heavy third-party dependencies (locust, OpenTelemetry,
OpenFeature, Playwright) so they can run with the standard library only:

    python3 -m unittest src/load-generator/test_agentic_load.py

or from this directory:

    python3 -m unittest test_agentic_load.py
"""

import importlib.util
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
FLAGD_CONFIG = REPO_ROOT / "src" / "flagd" / "demo.flagd.json"
DOCKERFILE = HERE / "Dockerfile"
PROMPTS_JSON = HERE / "prompts.json"
LOCUSTFILE = HERE / "locustfile.py"


def _stub_module(name):
    module = mock.MagicMock(name=name)
    module.__name__ = name
    sys.modules[name] = module
    return module


def _install_import_stubs():
    """Register fake modules so locustfile.py imports without real deps."""
    for name in [
        "locust_plugins",
        "locust_plugins.users",
        "locust_plugins.users.playwright",
        "opentelemetry",
        "opentelemetry._logs",
        "opentelemetry.baggage",
        "opentelemetry.context",
        "opentelemetry.exporter",
        "opentelemetry.exporter.otlp",
        "opentelemetry.exporter.otlp.proto",
        "opentelemetry.exporter.otlp.proto.http",
        "opentelemetry.exporter.otlp.proto.http._log_exporter",
        "opentelemetry.exporter.otlp.proto.http.metric_exporter",
        "opentelemetry.exporter.otlp.proto.http.trace_exporter",
        "opentelemetry.instrumentation",
        "opentelemetry.instrumentation.jinja2",
        "opentelemetry.instrumentation.logging",
        "opentelemetry.instrumentation.requests",
        "opentelemetry.instrumentation.system_metrics",
        "opentelemetry.instrumentation.urllib3",
        "opentelemetry.metrics",
        "opentelemetry.sdk",
        "opentelemetry.sdk._logs",
        "opentelemetry.sdk._logs.export",
        "opentelemetry.sdk.metrics",
        "opentelemetry.sdk.metrics.export",
        "opentelemetry.sdk.resources",
        "opentelemetry.sdk.trace",
        "opentelemetry.sdk.trace.export",
        "opentelemetry.trace",
        "openfeature",
        "openfeature.contrib",
        "openfeature.contrib.hook",
        "openfeature.contrib.hook.opentelemetry",
        "openfeature.contrib.provider",
        "openfeature.contrib.provider.ofrep",
        "playwright",
        "playwright.async_api",
    ]:
        _stub_module(name)

    locust = types.ModuleType("locust")

    class HttpUser:
        def __init__(self, *args, **kwargs):
            pass

    def task(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        return lambda fn: fn

    def between(start, end):
        return (start, end)

    locust.HttpUser = HttpUser
    locust.task = task
    locust.between = between
    sys.modules["locust"] = locust


def _load_locustfile():
    """Import locustfile.py with stubbed deps; people.json is cwd-relative."""
    _install_import_stubs()
    previous_cwd = os.getcwd()
    previous_ofrep = os.environ.get("OFREP_ENDPOINT")
    os.environ["OFREP_ENDPOINT"] = "http://localhost:8016"
    os.chdir(HERE)
    try:
        spec = importlib.util.spec_from_file_location("locustfile", LOCUSTFILE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        os.chdir(previous_cwd)
        if previous_ofrep is None:
            del os.environ["OFREP_ENDPOINT"]
        else:
            os.environ["OFREP_ENDPOINT"] = previous_ofrep
    return module


class PromptsFixtureTests(unittest.TestCase):
    def test_prompts_json_is_valid_and_non_empty(self):
        with open(PROMPTS_JSON) as f:
            prompts = json.load(f).get("prompts", [])
        self.assertIsInstance(prompts, list)
        self.assertTrue(prompts)
        self.assertTrue(all(isinstance(p, str) and p for p in prompts))

    def test_dockerfile_copies_prompts_json(self):
        copy_lines = [
            line.strip()
            for line in DOCKERFILE.read_text().splitlines()
            if line.strip().startswith("COPY")
        ]
        self.assertTrue(
            any("prompts.json" in line for line in copy_lines),
            "Dockerfile must COPY prompts.json into the image",
        )


class FlagdConfigTests(unittest.TestCase):
    def test_agentic_load_defaults_to_on(self):
        with open(FLAGD_CONFIG) as f:
            flag = json.load(f)["flags"]["loadGeneratorAgenticLoad"]
        self.assertEqual(flag["defaultVariant"], "on")
        self.assertEqual(
            flag["variants"],
            {"off": 0, "low": 10, "medium": 50, "high": 90, "on": 100},
        )


class AgenticLoadTaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lg = _load_locustfile()

    def _make_user(self):
        user = self.lg.WebsiteUser.__new__(self.lg.WebsiteUser)
        user.client = mock.MagicMock()
        user.tracer = mock.MagicMock()
        return user

    def _set_flag_value(self, value):
        client = self.lg.api.get_client.return_value
        client.get_integer_value.return_value = value

    def _posts(self, user):
        return [
            call
            for call in user.client.post.call_args_list
            if "/prompt" in str(call)
        ]

    def test_module_loads_prompts(self):
        self.assertTrue(self.lg.agent_prompts)
        self.assertTrue(
            all(isinstance(p, str) and p for p in self.lg.agent_prompts)
        )

    def test_zero_percent_disables_agent_requests(self):
        self._set_flag_value(0)
        user = self._make_user()
        user.ask_agent()
        user.client.post.assert_not_called()

    def test_hundred_percent_always_sends_agent_request(self):
        self._set_flag_value(100)
        user = self._make_user()
        user.ask_agent()
        self.assertEqual(len(self._posts(user)), 1)

    def test_intermediate_percent_is_probabilistic(self):
        user = self._make_user()
        self._set_flag_value(50)
        with mock.patch.object(self.lg.random, "random", return_value=0.4):
            user.ask_agent()
        self.assertEqual(len(self._posts(user)), 1)
        user.client.post.reset_mock()
        with mock.patch.object(self.lg.random, "random", return_value=0.6):
            user.ask_agent()
        user.client.post.assert_not_called()

    def test_flag_evaluation_uses_100_fallback(self):
        # A missing flag or unreachable flagd must not disable the agent
        # traffic that exists on main; the OpenFeature default is 100.
        user = self._make_user()
        self._set_flag_value(100)  # what OpenFeature returns via the default
        user.ask_agent()
        self.lg.api.get_client.return_value.get_integer_value.assert_called_with(
            "loadGeneratorAgenticLoad", 100
        )
        self.assertEqual(len(self._posts(user)), 1)


if __name__ == "__main__":
    unittest.main()
