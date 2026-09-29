import json
from datetime import datetime



def get_time()->str:
    """获取当前日期与时间（含中文星期），返回 JSON 字符串。"""
    now = datetime.now()
    week_map = {0:"星期一",1:"星期二",2:"星期三",3:"星期四",4:"星期五",5:"星期六",6:"星期日"}
    week_cn = week_map[now.weekday()]
    return json.dumps( {
        "date" : now.strftime("%Y/%m/%d"),
        "time" : now.strftime("%H:%M:%S"),
        "week" : week_cn,
        "full_date" : f"{now.strftime('%Y/%m/%d  %H:%M:%S')} {week_cn}"},ensure_ascii=False)
print(get_time())
GET_TIME = {
    "type" : "function",
    "function" : {
        "name": "get_time",
        "description":"获取当前真实日期时间并附带星期几；仅用于回答现在几点、今天几号、星期几以及基于当前时间做推算，禁止查询历史事件时间。",
        "parameters": {
            "type" : "object",
            "properties": {},
            "required": [],
    },
}}

