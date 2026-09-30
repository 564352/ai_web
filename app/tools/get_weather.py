import json
import logging
import os
import httpx
KEY = os.getenv("QWEATHER_KEY")
HOST = "https://pk5pwfqrke.re.qweatherapi.com"     # ← 你的专属主机
H = {"X-QW-Api-Key": KEY}                          # ← 用请求头认证，不是 ?key=
def get_weather(city)->str:
    """按中文城市名查询实时天气（温度、体感、天气现象、风力、湿度），返回 JSON 字符串。"""
    r1 = httpx.get(f"{HOST}/geo/v2/city/lookup",
                        params={"location":city}, headers=H, timeout=10)
    if r1.status_code != 200:
        return json.dumps({"error": "天气服务暂时不可用"}, ensure_ascii=False)
    data1 = r1.json()
    if data1.get("code") != "200":
        return json.dumps({"error": "城市查询失败，请稍后再试"}, ensure_ascii=False)
    location = data1.get("location") or []
    if not location:
        logging.error(f"城市列表为{location}")
        return json.dumps({"error": f"没找到城市：{city}"}, ensure_ascii=False)
    loc_id =location[0]["id"]
    r2 = httpx.get(f"{HOST}/v7/weather/now",params={"location": loc_id}, headers=H, timeout=10)
    if r2.status_code != 200:
        return json.dumps({"error": "天气查询失败，请稍后再试"}, ensure_ascii=False)
    now = r2.json()["now"]
    return json.dumps({
        "city": location[0]["name"],  # 用和风返回的标准名，比用户输入的准
        "temp": f"{now['temp']}°C",
        "feels_like": f"{now['feelsLike']}°C",
        "text": now["text"],
        "wind": f"{now['windDir']}{now['windScale']}级",
        "humidity": f"{now['humidity']}%",
        "icon": now["icon"]
    }, ensure_ascii=False)

GET_WEATHER = {
    "type" : "function",
            "function" : {
            "name": "get_weather",
            "description":"按中文城市名查询该城市当前的实时天气，返回温度、体感温度、天气现象、风向风力和湿度；仅用于用户询问当下天气时调用，不能用于查询天气预报、历史天气或空气质量。",
            "parameters": {
            "type" : "object",
            "properties": {"city": {"type":"string","description":"中文城市名，如北京、上海、深圳"}},
            "required": ["city"],
    },
}




}


