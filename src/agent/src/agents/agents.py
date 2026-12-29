#!/usr/bin/python

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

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
from vcr.errors import (
    CannotOverwriteExistingCassetteException,
    UnhandledHTTPRequestError,
)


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

    async def handle_prompt(self, request: ChatRequest):
        return await self.run_agent(request.message, request.history)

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
        except (
            CannotOverwriteExistingCassetteException,
            UnhandledHTTPRequestError,
        ) as e:
            raise HTTPException(
                status_code=422,
                detail=(
                    "No recorded response matches this prompt in replay mode. "
                    "Try a recorded prompt or configure an LLM API key."
                ),
            ) from e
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
