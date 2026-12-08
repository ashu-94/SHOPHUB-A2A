
import os

from dataclasses import dataclass
from secrets import compare_digest

from fastapi import Depends, HTTPException

from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)


@dataclass(frozen=True)
class Identity:
    user: str
    merchant: str | None


bearer = HTTPBearer(auto_error=False)


def get_identity(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(bearer)
):

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"}
        )

    accounts = [
        (
            os.getenv("MERCHANT_A_TOKEN"),
            Identity("staff_a", "merchant_a")
        ),
        (
            os.getenv("MERCHANT_B_TOKEN"),
            Identity("staff_b", "merchant_b")
        ),
        (
            os.getenv("NO_MERCHANT_TOKEN"),
            Identity("staff_unassigned", None)
        ),
    ]

    configured = [
        token for token, _ in accounts if token
    ]

    if len(set(configured)) != len(configured):
        raise HTTPException(
            status_code=503,
            detail="Invalid authentication configuration"
        )

    for token, identity in accounts:

        if token and compare_digest(
            credentials.credentials.encode(),
            token.encode()
        ):
            return identity

    raise HTTPException(
        status_code=401,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )


def require_merchant(
    identity: Identity = Depends(get_identity)
):

    if identity.merchant is None:
        raise HTTPException(
            status_code=403,
            detail="No merchant assigned"
        )

    return identity
