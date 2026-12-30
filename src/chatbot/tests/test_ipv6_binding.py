# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import http.client
import os
import socket
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.chat_interface.chat_interface import (  # noqa: E402
    ChatAgentUI,
    ChatUiConfig,
    get_chat_ui_config,
)


class ChatUiConfigIpv6Tests(unittest.TestCase):
    def _config_with_env(self, env):
        clean = {
            k: v
            for k, v in os.environ.items()
            if k not in ("IPV6_ENABLED", "CHATBOT_ENDPOINT")
        }
        clean.update(env)
        with mock.patch.dict(os.environ, clean, clear=True):
            return get_chat_ui_config()

    def test_ipv6_enabled_enables_dual_stack(self):
        config = self._config_with_env({"IPV6_ENABLED": "true"})
        self.assertTrue(config.dualStack)
        self.assertEqual(config.uiBaseUrl, "0.0.0.0")

    def test_ipv6_disabled_keeps_gradio_launch(self):
        for env in ({}, {"IPV6_ENABLED": "false"}, {"IPV6_ENABLED": ""}):
            config = self._config_with_env(env)
            self.assertFalse(config.dualStack)
            self.assertEqual(config.uiBaseUrl, "0.0.0.0")

    def test_explicit_endpoint_wins_over_ipv6_flag(self):
        config = self._config_with_env(
            {"IPV6_ENABLED": "true", "CHATBOT_ENDPOINT": "10.1.2.3"}
        )
        self.assertFalse(config.dualStack)
        self.assertEqual(config.uiBaseUrl, "10.1.2.3")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get_status(host, port):
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.request("GET", "/")
        return conn.getresponse().status
    finally:
        conn.close()


def _wait_for_server(host, port, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            return _get_status(host, port)
        except OSError:
            time.sleep(0.25)
    raise AssertionError(f"server did not answer on {host}:{port}")


class ChatbotListenerTests(unittest.TestCase):
    """Launch the real Gradio UI and verify which address families answer."""

    def _launch(self, **config_kwargs):
        port = _free_port()
        config = ChatUiConfig(
            uiBaseUrl=config_kwargs.pop("uiBaseUrl", "0.0.0.0"),
            uiPort=port,
            sessionId="test",
            timeout=1,
            agentBaseUrl="http://127.0.0.1:1/prompt",
            **config_kwargs,
        )
        ui = ChatAgentUI(config)
        thread = threading.Thread(target=ui.launch, daemon=True)
        thread.start()
        return port

    def test_dual_stack_listener_accepts_ipv4_and_ipv6(self):
        port = self._launch(dualStack=True)

        self.assertEqual(_wait_for_server("127.0.0.1", port), 200)
        self.assertEqual(_wait_for_server("::1", port), 200)

    def test_ipv4_wildcard_listener_still_serves_ipv4(self):
        port = self._launch()

        self.assertEqual(_wait_for_server("127.0.0.1", port), 200)


if __name__ == "__main__":
    unittest.main()
