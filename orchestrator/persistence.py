import os
import json

from hashlib import sha256

from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import (
    AsyncPostgresSaver
)


@asynccontextmanager
async def get_checkpointer():

    database_url = os.environ["DATABASE_URL"]

    async with AsyncPostgresSaver.from_conn_string(
        database_url
    ) as checkpointer:

        yield checkpointer


async def initialize_database():

    async with get_checkpointer() as checkpointer:

        await checkpointer.setup()


def make_thread_id(
    identity: dict,
    conversation_id: str
) -> str:

    merchant = identity.get("merchant")
    user = identity.get("user")

    if not merchant or not user:
        raise PermissionError(
            "Invalid merchant identity"
        )

    if not conversation_id.strip():
        raise ValueError(
            "Conversation ID is required"
        )

    scope = json.dumps([
        merchant,
        user,
        conversation_id
    ])

    return sha256(
        scope.encode("utf-8")
    ).hexdigest()