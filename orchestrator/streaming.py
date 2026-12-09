import json


def sse_event(event: str, data: dict) -> str:

    return (
        f"event: {event}\n"
        f"data: {json.dumps(data)}\n\n"
    )


async def stream_tool_events(graph, inputs, config):

    async for event in graph.astream_events(
        inputs,
        config=config,
        version="v2"
    ):

        event_type = event["event"]

        if event_type == "on_tool_start":

            yield sse_event(
                "tool_started",
                {
                    "tool": event["name"],
                    "run_id": str(event["run_id"])
                }
            )

        elif event_type in ("on_tool_end", "on_tool_error"):

            yield sse_event(
                "tool_finished",
                {
                    "tool": event["name"],
                    "run_id": str(event["run_id"])
                }
            )