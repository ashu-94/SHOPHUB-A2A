import os

import httpx

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from langchain_core.messages import HumanMessage

from orchestrator.graph import build_graph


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

    await verify_identity(authorization)

    graph = build_graph(authorization)

    result = await graph.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content=request.message
                )
            ]
        },
        config={
            "recursion_limit": 10
        }
    )

    return {
        "answer": result["messages"][-1].content
    }