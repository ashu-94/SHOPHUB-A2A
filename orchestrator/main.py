import os

import httpx

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from langchain_core.messages import HumanMessage

from orchestrator.graph import build_graph

from typing import Literal
from langgraph.types import Command

from uuid import uuid4

from orchestrator.persistence import (
    get_checkpointer,
    make_thread_id
)

from fastapi.responses import StreamingResponse

from orchestrator.streaming import (
    sse_event,
    stream_tool_events
)

STORE_API_URL = os.getenv(
    "STORE_API_URL",
    "http://127.0.0.1:8001"
)


app = FastAPI(
    title="ShopHub AI Assistant",
    version="1.0.0"
)


class ChatRequest(BaseModel):

    message: str = Field(
        min_length=1,
        max_length=4000
    )

    conversation_id: str | None = None

class ApprovalRequest(BaseModel):

    conversation_id: str = Field(
        min_length=1,
        max_length=128
    )

    proposal_id: str = Field(
        min_length=1
    )

    decision: Literal["approve", "reject"]


@app.get("/health")
async def health():

    return {"status": "ok"}


async def verify_identity(authorization: str):

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authorization required"
        )

    try:

        async with httpx.AsyncClient(
            timeout=10.0
        ) as client:

            response = await client.get(
                f"{STORE_API_URL}/auth/me",
                headers={
                    "Authorization": authorization
                }
            )

            if response.status_code == 401:
                raise HTTPException(
                    status_code=401,
                    detail="Invalid credentials"
                )

            if response.status_code == 403:
                raise HTTPException(
                    status_code=403,
                    detail="Access denied"
                )

            response.raise_for_status()

            identity = response.json()

    except (httpx.HTTPError, ValueError):

        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable"
        )

    if not isinstance(identity, dict) or not identity.get("merchant"):

        raise HTTPException(
            status_code=403,
            detail="No merchant assigned"
        )

    return identity


@app.post("/chat")
async def chat(
    request: ChatRequest,
    authorization: str = Header(default="")
):

    identity = await verify_identity(authorization)

    conversation_id = (
        request.conversation_id
        or str(uuid4())
    )

    thread_id = make_thread_id(
        identity,
        conversation_id
    )

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 10
    }

    async with get_checkpointer() as checkpointer:

        graph = build_graph(
            authorization,
            checkpointer=checkpointer,
            identity=identity
        )

        snapshot = await graph.aget_state(config)
    
        if "human_approval" in snapshot.next:
            
            raise HTTPException(
             status_code=409,
             detail="A proposal is awaiting approval or rejection"
    )

        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content=request.message
                    )
                ]
            },
            config=config
        )
        
        if result.get("__interrupt__"):

          interrupt_data = (
            result["__interrupt__"][0].value
        )

          return {
            "conversation_id": conversation_id,
            "status": "approval_required",
            "proposal": interrupt_data["proposal"]
        }

    return {
        "conversation_id": conversation_id,
        "answer": result["messages"][-1].content
    }

@app.post("/approval")
async def approve_order(
    request: ApprovalRequest,
    authorization: str = Header(default="")
):

    identity = await verify_identity(authorization)

    thread_id = make_thread_id(
        identity,
        request.conversation_id
    )

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 15
    }

    async with get_checkpointer() as checkpointer:

        graph = build_graph(
            authorization,
            checkpointer=checkpointer,
            identity=identity
        )

        snapshot = await graph.aget_state(config)

        if "human_approval" not in snapshot.next:

            raise HTTPException(
                status_code=409,
                 detail="A proposal is awaiting approval or rejection"
            )

        proposal = snapshot.values.get("proposal")

        if not proposal:

            raise HTTPException(
                status_code=404,
                detail="A proposal is awaiting approval or rejection"
            )

        if proposal.get("merchant") != identity["merchant"]:

            raise HTTPException(
                status_code=404,
                detail="Proposal not found"
            )

        if proposal.get("requested_by") != identity["user"]:

            raise HTTPException(
                status_code=404,
                detail="Proposal not found"
            )

        if proposal["proposal_id"] != request.proposal_id:

            raise HTTPException(
                status_code=409,
                detail="Proposal ID mismatch"
            )

        result = await graph.ainvoke(
            Command(
                resume={
                    "proposal_id": request.proposal_id,
                    "decision": request.decision
                }
            ),
            config=config
        )

    return {
        "conversation_id": request.conversation_id,
        "proposal_id": request.proposal_id,
        "decision": request.decision,
        "answer": result["messages"][-1].content
    }


@app.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    authorization: str = Header(default="")
):

    identity = await verify_identity(authorization)

    conversation_id = (
        request.conversation_id
        or str(uuid4())
    )

    thread_id = make_thread_id(
        identity,
        conversation_id
    )

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 15
    }

    async def generate():

        try:

            async with get_checkpointer() as checkpointer:

                graph = build_graph(
                    authorization,
                    checkpointer=checkpointer,
                    identity=identity
                )

                snapshot = await graph.aget_state(config)

                if "human_approval" in snapshot.next:

                    yield sse_event(
                        "approval_required",
                        {
                            "conversation_id": conversation_id,
                            "proposal": snapshot.values.get("proposal")
                        }
                    )

                    return

                inputs = {
                    "messages": [
                        HumanMessage(
                            content=request.message
                        )
                    ]
                }

                async for event in stream_tool_events(
                    graph,
                    inputs,
                    config
                ):

                    yield event

                snapshot = await graph.aget_state(config)

                if "human_approval" in snapshot.next:

                    yield sse_event(
                        "approval_required",
                        {
                            "conversation_id": conversation_id,
                            "proposal": snapshot.values.get("proposal")
                        }
                    )

                    return

                messages = snapshot.values.get(
                    "messages",
                    []
                )

                yield sse_event(
                    "final_response",
                    {
                        "conversation_id": conversation_id,
                        "answer": (
                            messages[-1].content
                            if messages
                            else "No response generated"
                        )
                    }
                )

        except Exception:

            yield sse_event(
                "error",
                {
                    "message": "Unable to complete the request"
                }
            )

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )