#!/usr/bin/python

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import asyncio
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from src.agents.agents import Agent, ChatRequest


@pytest.fixture
def agent(monkeypatch):
    monkeypatch.setenv("AGENT_PROMPT_MESSAGE_MAX_CHARS", "4000")
    monkeypatch.setenv("AGENT_PROMPT_HISTORY_MAX_ENTRIES", "20")
    monkeypatch.setenv("AGENT_PROMPT_HISTORY_MAX_CHARS", "20000")
    monkeypatch.setenv("AGENT_PROMPT_HISTORY_ENTRY_MAX_CHARS", "4000")
    return Agent()


@pytest.fixture
def client(agent):
    return TestClient(agent.app)


def entry(role, content):
    return {"role": role, "content": content}


def test_validate_and_trim_history_none(agent):
    assert agent._validate_and_trim_history(None) == []


def test_validate_and_trim_history_empty_list(agent):
    assert agent._validate_and_trim_history([]) == []


def test_validate_and_trim_history_preserves_order(agent):
    history = [entry("user", "Hello"), entry("assistant", "Hi there")]
    result = agent._validate_and_trim_history(history)
    assert result == history


def test_validate_and_trim_history_keeps_newest_entries(agent):
    agent.promptHistoryMaxEntries = 2
    history = [
        entry("user", "Message 1"),
        entry("assistant", "Response 1"),
        entry("user", "Message 2"),
        entry("assistant", "Response 2"),
        entry("user", "Message 3"),
    ]
    result = agent._validate_and_trim_history(history)
    assert result == [entry("assistant", "Response 2"), entry("user", "Message 3")]
    assert len(history) == 5


def test_validate_and_trim_history_drops_oversized_retained_entry(agent):
    agent.promptHistoryMaxEntries = 3
    agent.promptHistoryEntryMaxChars = 60
    big = entry("assistant", "x" * 200)
    history = [entry("user", "old"), big, entry("user", "new")]
    result = agent._validate_and_trim_history(history)
    assert result == [entry("user", "old"), entry("user", "new")]


def test_validate_and_trim_history_drops_oldest_until_aggregate_fits(agent):
    agent.promptHistoryMaxChars = 80
    history = [
        entry("user", "first message"),
        entry("assistant", "second response"),
        entry("user", "third message"),
    ]
    result = agent._validate_and_trim_history(history)
    assert len(json.dumps(result, ensure_ascii=False)) <= 80
    assert result[-1] == entry("user", "third message")
    assert result == history[len(history) - len(result) :]


def test_validate_and_trim_history_drops_all_when_aggregate_too_small(agent):
    agent.promptHistoryMaxChars = 10
    history = [entry("user", "hello"), entry("assistant", "hi")]
    assert agent._validate_and_trim_history(history) == []


def test_validate_and_trim_history_original_list_unchanged(agent):
    history = [entry("user", "a"), entry("assistant", "b"), entry("user", "c")]
    snapshot = [dict(e) for e in history]
    agent._validate_and_trim_history(history)
    assert history == snapshot


def test_validate_and_trim_history_twenty_two_entries_with_oversized_oldest(agent):
    agent.promptHistoryMaxEntries = 20
    agent.promptHistoryEntryMaxChars = 100
    history = [entry("assistant", "x" * 500)] + [
        entry("user", f"msg {i}") for i in range(21)
    ]
    result = agent._validate_and_trim_history(history)
    assert len(result) == 20
    assert result[-1] == entry("user", "msg 20")


def test_handle_prompt_message_at_exact_limit(agent):
    agent.promptMessageMaxChars = 10
    request = ChatRequest(message="1234567890", history=None)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "ok"}
        result = asyncio.run(agent.handle_prompt(request))
    assert result == {"response": "ok"}
    mock_run_agent.assert_awaited_once_with("1234567890", [])


def test_handle_prompt_message_one_char_over_limit(agent):
    agent.promptMessageMaxChars = 10
    request = ChatRequest(message="12345678901", history=None)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(agent.handle_prompt(request))
    assert exc_info.value.status_code == 413
    mock_run_agent.assert_not_awaited()


def test_handle_prompt_oversized_message_no_llm(agent):
    agent.promptMessageMaxChars = 10
    request = ChatRequest(message="x" * 11, history=None)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(agent.handle_prompt(request))
    assert exc_info.value.status_code == 413
    assert "Message exceeds maximum size" in exc_info.value.detail
    mock_run_agent.assert_not_awaited()


def test_handle_prompt_empty_history_accepted(agent):
    request = ChatRequest(message="hi", history=[])
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "ok"}
        result = asyncio.run(agent.handle_prompt(request))
    assert result == {"response": "ok"}
    mock_run_agent.assert_awaited_once_with("hi", [])


def test_handle_prompt_valid_history_reaches_run_agent(agent):
    history = [entry("user", "Hello"), entry("assistant", "Hi")]
    request = ChatRequest(message="How are you?", history=history)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "ok"}
        result = asyncio.run(agent.handle_prompt(request))
    assert result == {"response": "ok"}
    mock_run_agent.assert_awaited_once_with("How are you?", history)


def test_handle_prompt_history_pruned_before_run_agent(agent):
    agent.promptHistoryMaxEntries = 2
    history = [entry("user", f"m{i}") for i in range(5)]
    request = ChatRequest(message="hi", history=history)
    with patch.object(agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "ok"}
        asyncio.run(agent.handle_prompt(request))
    mock_run_agent.assert_awaited_once_with("hi", history[-2:])


def test_handle_prompt_custom_limits_from_env(monkeypatch):
    monkeypatch.setenv("AGENT_PROMPT_MESSAGE_MAX_CHARS", "5")
    monkeypatch.setenv("AGENT_PROMPT_HISTORY_MAX_ENTRIES", "3")
    monkeypatch.setenv("AGENT_PROMPT_HISTORY_MAX_CHARS", "100000")
    monkeypatch.setenv("AGENT_PROMPT_HISTORY_ENTRY_MAX_CHARS", "100000")
    custom_agent = Agent()
    request = ChatRequest(message="12345", history=None)
    with patch.object(custom_agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        mock_run_agent.return_value = {"response": "ok"}
        asyncio.run(custom_agent.handle_prompt(request))
    mock_run_agent.assert_awaited_once()
    request = ChatRequest(message="123456", history=None)
    with patch.object(custom_agent, "run_agent", new_callable=AsyncMock) as mock_run_agent:
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(custom_agent.handle_prompt(request))
    assert exc_info.value.status_code == 413
    mock_run_agent.assert_not_awaited()


def test_prompt_malformed_history_returns_422(client):
    for bad_history in ("not-a-list", [{"role": "user"}, "not-a-dict"], [42]):
        response = client.post(
            "/prompt", json={"message": "hi", "history": bad_history}
        )
        assert response.status_code == 422, bad_history


def test_prompt_oversized_message_returns_413(client, agent):
    agent.promptMessageMaxChars = 10
    response = client.post("/prompt", json={"message": "x" * 11})
    assert response.status_code == 413
