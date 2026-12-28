from datetime import datetime

from .base import Tool


def get_current_time():
    return datetime.now().strftime("%A, %d %B %Y, %I:%M %p")


TOOLS = [
    Tool(
        name="get_current_time",
        description="Use this whenever the user asks for the current time or date.",
        func=get_current_time,
    )
]
