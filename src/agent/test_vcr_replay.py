# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import os
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from src.agents.agents import Agent
from src.agents.patch_vcr import vcr_record_mode
from vcr.cassette import Cassette
from vcr.errors import (
    CannotOverwriteExistingCassetteException,
    UnhandledHTTPRequestError,
)
from vcr.request import Request


class VcrReplayModeTest(unittest.IsolatedAsyncioTestCase):
    def test_record_mode_defaults_to_none_without_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(vcr_record_mode(), "none")

    def test_record_mode_defaults_to_new_episodes_with_api_key(self):
        with patch.dict(os.environ, {"API_KEY": "test-key"}, clear=True):
            self.assertEqual(vcr_record_mode(), "new_episodes")

    def test_record_mode_honors_explicit_override(self):
        with patch.dict(os.environ, {"VCR_RECORD_MODE": "all"}, clear=True):
            self.assertEqual(vcr_record_mode(), "all")

    async def test_replay_miss_returns_http_422(self):
        cassette = Cassette("test_cassette.yaml", record_mode="none")
        req = Request("POST", "https://local-llm.com/chat/completions", "", {})
        for exc in (
            CannotOverwriteExistingCassetteException(
                cassette=cassette,
                failed_request=req,
            ),
            UnhandledHTTPRequestError("threshold miss"),
        ):
            with self.subTest(exc=type(exc).__name__):
                fake_agent = AsyncMock()
                fake_agent.ainvoke.side_effect = exc
                agent = Agent()
                with (
                    patch("src.agents.agents.ChatLLM"),
                    patch("src.agents.agents.create_agent", return_value=fake_agent),
                    patch.object(agent, "get_tool_list", AsyncMock(return_value=[])),
                    patch("src.agents.agents.get_int_feature_flag", return_value=0),
                ):
                    with self.assertRaises(HTTPException) as ctx:
                        await agent.run_agent("Unrecorded question")
                self.assertEqual(ctx.exception.status_code, 422)
                self.assertIn("replay mode", ctx.exception.detail)


if __name__ == "__main__":
    unittest.main()
