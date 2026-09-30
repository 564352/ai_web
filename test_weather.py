import os
import httpx

KEY = os.getenv("QWEATHER_KEY")
HOST = "https://pk5pwfqrke.re.qweatherapi.com"     # ← 你的专属主机
H = {"X-QW-Api-Key": KEY}                          # ← 用请求头认证，不是 ?key=

print("Key 读到了吗:", (KEY[:5] + "...") if KEY else "没读到 → 重启 PyCharm")

# 第 1 步：城市名 → LocationID
r1 = httpx.get(f"{HOST}/geo/v2/city/lookup",
               params={"location": "北京"}, headers=H, timeout=10)
print("【1】HTTP", r1.status_code, "| code =", r1.json().get("code"))
print("    完整返回:", r1.json())

# 第 2 步：LocationID → 天气
loc_id = r1.json()["location"][0]["id"]
r2 = httpx.get(f"{HOST}/v7/weather/now",
               params={"location": loc_id}, headers=H, timeout=10)
print("\n【2】HTTP", r2.status_code)
print("    完整返回:", r2.json())
