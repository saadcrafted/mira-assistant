from .base import Tool


def make_memory_tools(store):
    """Build the two memory tools around a MemoryStore."""
    return [
        Tool(
            name="save_memory",
            description=(
                "Save important long-term information when the user explicitly "
                "asks you to remember it."
            ),
            func=store.add,
            parameters={
                "type": "object",
                "properties": {
                    "memory": {
                        "type": "string",
                        "description": "A single clear sentence describing the memory.",
                    }
                },
                "required": ["memory"],
            },
        ),
        Tool(
            name="read_memory",
            description=(
                "Search long-term memory when previously stored user information "
                "is relevant to the current request."
            ),
            func=store.search,
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "A short query describing the memory to retrieve.",
                    }
                },
                "required": ["query"],
            },
        ),
    ]
