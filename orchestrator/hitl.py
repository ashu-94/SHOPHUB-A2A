from langgraph.types import interrupt


def human_approval(state: dict) -> dict:

    proposal = state["proposal"]

    decision = interrupt(
        {
            "type": "approval_required",
            "proposal": proposal
        }
    )

    if not isinstance(decision, dict):
        raise ValueError("Invalid approval decision")

    if decision.get("proposal_id") != proposal["proposal_id"]:
        raise ValueError("Proposal ID mismatch")

    action = decision.get("decision")

    if action not in ("approve", "reject"):
        raise ValueError("Decision must be approve or reject")

    return {
        "approval_decision": action
    }