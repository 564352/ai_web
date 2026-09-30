from .get_time import get_time, GET_TIME
from  .get_weather import get_weather,GET_WEATHER

__all__ = ["get_time", "GET_TIME", "TOOLS_SCHEMA", "TOOL_REGISTRY","get_weather","GET_WEATHER"]

TOOLS_SCHEMA = [GET_TIME, GET_WEATHER]
TOOL_REGISTRY = {"get_time": get_time, "get_weather": get_weather}
