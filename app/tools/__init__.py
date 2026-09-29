from .get_time import get_time, GET_TIME

__all__ = ["get_time", "GET_TIME", "TOOLS_SCHEMA", "TOOL_REGISTRY"]

TOOLS_SCHEMA = [GET_TIME]
TOOL_REGISTRY = {"get_time": get_time}
