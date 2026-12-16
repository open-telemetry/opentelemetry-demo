#!/usr/bin/python

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import os
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from src.agents.agents import Agent, ChatRequest


@pytest.fixture
def agent():
    os.environ["AGENT_PROMPT_MESSAGE_MAX_CHARS"] = "4000"
    os.environ["AGENT_PROMPT_HISTORY_MAX_ENTRIES"] = "20"
    os.environ["AGENT_PROMPT_HISTORY_MAX_CHARS"] = "20000"
    os.environ["AGENT_PROMPT_HISTORY_ENTRY_MAX_CHARS"] = "4000"
    return Agent()


@pytest.fixture
def client(agent):
    return TestClient(agent.app)


def test_validate_and_trim_history_none(agent):
    result = agent._validate_and_trim_history(None)
    assert result == []


def test_validate_and_trim_history_empty_list(agent):
    result = agent._validate_and_trim_history([])
    assert result == []


def test_validate_and_trim_history_normal(agent):
    history = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there"},
    ]
    result = agent._validate_and_trim_history(history)
    assert result == history


def test_validate_and_trim_history_trimming(agent):
    agent.promptHistoryMaxEntries = 2
    history = [
        {"role": "user", "content": "Message 1"},
        {"role": "assistant", "content": "Response 1"},
        {"role": "user", "content": "Message 2"},
        {"role": "assistant", "content": "Response 2"},
        {"role": "user", "content": "Message 3"},
    ]
    result = agent._validate_and_trim_history(history)
    assert len(result) == 2
    assert result[0] == {"role": "assistant", "content": "Response 2"}
    assert result[1] == {"role": "user", "content": "Message 3"}


def test_validate_and_trim_history_invalid_type(agent):
    with pytest.raises(HTTPException) as exc_info:
        agent._validate_and_trim_history("not a list")
    assert exc_info.value.status_code == 413
    assert "History must be a list" in exc_info.value.detail


def test_validate_and_trim_history_invalid_entry_type(agent):
    history = [{"role": "user"}, "not a dict"]
    with pytest.raises(HTTPException) as exc_info:
        agent._validate_and_trim_history(history)
    assert exc_info.value.status_code == 413
    assert "Each history entry must be a dictionary" in exc_info.value.detail


def test_validate_and_trim_history_oversized_entry(agent):
    agent.promptHistoryEntryMaxChars = 10
    history = [{"role": "user", "content": "This is a very long message that exceeds the limit"}]
    with pytest.raises(HTTPException) as exc_info:
        agent._validate_and_trim_history(history)
    assert exc_info.value.status_code == 413
    assert "History entry exceeds maximum size" in exc_info.value.detail


def test_validate_and_trim_history_oversized_aggregate(agent):
    agent.promptHistoryMaxChars = 50
    history = [
        {"role": "user", "content": "Message 1"},
        {"role": "assistant", "content": "Response 1"},
        {"role": "user", "content": "Message 2"},
    ]
    with pytest.raises(HTTPException) as exc_info:
        agent._validate_and_trim_history(history)
    assert exc_info.value.status_code == 413
    assert "History exceeds maximum aggregate size" in exc_info.value.detail


def test_handle_prompt_normal_message(agent):
    request = ChatRequest(message="Hello", history=None)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "test"}
        result = agent.handle_prompt(request)
        assert result is not None


def test_handle_prompt_oversized_message(agent):
    agent.promptMessageMaxChars = 10
    request = ChatRequest(message="This is a very long message", history=None)
    with pytest.raises(HTTPException) as exc_info:
        agent.handle_prompt(request)
    assert exc_info.value.status_code == 413
    assert "Message exceeds maximum size" in exc_info.value.detail


def test_handle_prompt_exact_limit_message(agent):
    agent.promptMessageMaxChars = 10
    request = ChatRequest(message="1234567890", history=None)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "test"}
        result = agent.handle_prompt(request)
        assert result is not None


def test_handle_prompt_one_char_over_limit(agent):
    agent.promptMessageMaxChars = 10
    request = ChatRequest(message="12345678901", history=None)
    with pytest.raises(HTTPException) as exc_info:
        agent.handle_prompt(request)
    assert exc_info.value.status_code == 413


def test_handle_prompt_empty_message(agent):
    request = ChatRequest(message="", history=None)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "test"}
        result = agent.handle_prompt(request)
        assert result is not None


def test_handle_prompt_with_valid_history(agent):
    history = [{"role": "user", "content": "Hello"}]
    request = ChatRequest(message="Hi", history=history)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "test"}
        result = agent.handle_prompt(request)
        assert result is not None
        mock_run_agent.assert_called_once()


def test_handle_prompt_with_oversized_history_entry(agent):
    agent.promptHistoryEntryMaxChars = 10
    history = [{"role": "user", "content": "This is too long"}]
    request = ChatRequest(message="Hi", history=history)
    with pytest.raises(HTTPException) as exc_info:
        agent.handle_prompt(request)
    assert exc_info.value.status_code == 413
