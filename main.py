import logging
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.request import Request
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from app.db import stop_db,info_db
from app.routers import preset_routers,sessions_routers,ai_routers




logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s  - %(levelname)s - [%(filename)s:%(lineno)d]-%(message)s',
                    handlers=[logging.FileHandler(Path(__file__).parent / 'app.log', 'a', encoding='UTF-8'),logging.StreamHandler()]
                    )
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
@asynccontextmanager
async def start_and_stop(_):
    logging.info("服务器启动了，开始创建engin引擎，初始化数据库连接池")
    await info_db()
    from app.db.database import engine  # ← 新增：info_db 之后 engine 才建好
    from app.db.models import Base  # ← 新增：拿到所有模型
    async with engine.begin() as conn:  # ← 新增：异步建表写法
        await conn.run_sync(Base.metadata.create_all)
    yield
    logging.info("服务器关闭了，开始释放资源！")
    await stop_db()


app = FastAPI(title="AI智能问答", description="一款基于人工智能的问答应用", version="1.0.0",lifespan=start_and_stop)

# 允许前端跨域访问（开发阶段放开所有来源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(preset_routers)
app.include_router(sessions_routers)
app.include_router(ai_routers)

@app.exception_handler(Exception)
async def exception_handler(request: Request, exc: Exception):
    logging.error(f'程序出现的问题是{exc},访问的url是{request}', exc_info=True)
    return JSONResponse(content={'code': 500, 'message': "对不起!服务器异常,请联系管理员", "data": None})
if __name__=="__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)


