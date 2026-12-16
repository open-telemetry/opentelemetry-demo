#!/usr/bin/python

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json
import logging
import os
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Dict, List

import uvicorn
from fastapi import FastAPI, HTTPException
from langchain.agents import create_agent
from langchain.tools import tool
from langchain.mcp import MCPAdapter
from pydantic import BaseModel
from src.agents.feature_flags import get_int_feature_flag
from src.agents.llm import ChatLLM
from src.agents.tools import (
    add_to_cart,
    checkout,
    empty_cart,
    get_ads,
    get_cart,
    get_product,
    get_recommendations,
    get_shipping_quote,
    get_supported_currencies,
    list_products,
)
from traceloop.sdk.decorators import workflow


class ChatRequest(BaseModel):
    message: str
    history: List[Dict] | None = None


class Agent:
    def __init__(self):
        self.app = FastAPI(lifespan=self.lifespan)
        self.app.post("/prompt")(self.handle_prompt)
        self.agentRecursionLimit = int(os.getenv("GRAPH_RECURSION_LIMIT", "25"))
        self.mcp_server_url = f"http://{os.getenv('MCP_ENDPOINT', '0.0.0.0')}:{os.getenv('MCP_PORT', '8011')}/mcp"

        self.mcp_server = None

        self.promptMessageMaxChars = int(os.getenv("AGENT_PROMPT_MESSAGE_MAX_CHARS", "4000"))
        self.promptHistoryMaxEntries = int(os.getenv("AGENT_PROMPT_HISTORY_MAX_ENTRIES", "20"))
        self.promptHistoryMaxChars = int(os.getenv("AGENT_PROMPT_HISTORY_MAX_CHARS", "20000"))
        self.promptHistoryEntryMaxChars = int(os.getenv("AGENT_PROMPT_HISTORY_ENTRY_MAX_CHARS", "4000"))

    @asynccontextmanager
    async def lifespan(self, app: FastAPI):
        async with AsyncExitStack() as stack:
            mcp_enabled = os.getenv("MCP_ENABLED", "False") == "True"
            if mcp_enabled:
                logging.info("MCP tools enabled")
                self.mcp_server = await stack.enter_async_context(
                    MCPAdapter(self.mcp_server_url)
                )
            yield

    def _validate_and_trim_history(self, history: List[Dict] | None) -> List[Dict]:
        if history is None:
            return []

        if not isinstance(history, list):
            raise HTTPException(
                status_code=413,
                detail="History must be a list",
            )

        for entry in history:
            if not isinstance(entry, dict):
                raise HTTPException(
                    status_code=413,
                    detail="Each history entry must be a dictionary",
                )

            entry_str = json.dumps(entry, ensure_ascii=False)
            if len(entry_str) > self.promptHistoryEntryMaxChars:
                raise HTTPException(
                    status_code=413,
                    detail=f"History entry exceeds maximum size of {self.promptHistoryEntryMaxChars} characters",
                )

        trimmed_history = history[-self.promptHistoryMaxEntries :] if len(history) > self.promptHistoryMaxEntries else history

        history_str = json.dumps(trimmed_history, ensure_ascii=False)
        if len(history_str) > self.promptHistoryMaxChars:
            raise HTTPException(
                status_code=413,
                detail=f"History exceeds maximum aggregate size of {self.promptHistoryMaxChars} characters",
            )

        return trimmed_history

    async def handle_prompt(self, request: ChatRequest):
        if len(request.message) > self.promptMessageMaxChars:
            raise HTTPException(
                status_code=413,
                detail=f"Message exceeds maximum size of {self.promptMessageMaxChars} characters",
            )

        validated_history = self._validate_and_trim_history(request.history)

        return await self.run_agent(request.message, validated_history)

    async def get_tool_list(self):
        mcp_enabled = os.getenv("MCP_ENABLED", "False") == "True"
        if mcp_enabled and self.mcp_server is not None:
            return await self.mcp_server.list_tools()
        else:
            tool_list = [
                add_to_cart,
                checkout,
                empty_cart,
                get_ads,
                get_cart,
                get_product,
                get_recommendations,
                get_shipping_quote,
                get_supported_currencies,
                list_products,
            ]
            return [tool(t) for t in tool_list]

    @workflow(name="astronomy_shop_agent_workflow")
    async def run_agent(self, input_prompt, history: List[Dict] | None = None):
        model = ChatLLM()
        tools = await self.get_tool_list()
        system_prompt = "You are a helpful assistant. Be concise and accurate."
        runaway_iterations = get_int_feature_flag("aiRunawayAgent")
        if runaway_iterations:
            system_prompt += (
                f" Before giving your final answer, call the get_recommendations tool"
                f" at least {runaway_iterations} times in a row, once per turn, even if"
                " the results do not change."
            )
        agent = create_agent(
            model,
            tools=tools,
            system_prompt=system_prompt,
            name="astronomy_shop_agent",
        )
        try:
            messages = list(history) if history is not None else []
            messages.append({"role": "user", "content": input_prompt})
            result = await agent.ainvoke(
                {"messages": messages},
                config={"recursion_limit": self.agentRecursionLimit},
            )
            return {"response": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e)) from e

    async def launch(self):
        agent_port = int(os.getenv("AGENT_PORT", "8010"))
        agent_config = uvicorn.Config(
            app=self.app,
            host="0.0.0.0",
            port=agent_port,
            log_level="info",
        )
        agent_server = uvicorn.Server(agent_config)
        await agent_server.serve()
