import os
import logging
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, async_session, async_sessionmaker
from pathlib import Path


BASE_DIR = Path(__file__).parent.parent.parent
env_path = BASE_DIR / "date.env"
load_dotenv(env_path)
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

DATABASE_URL = f"mysql+aiomysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine =None
session_factory = None
async def info_db():
    global engine,session_factory
    engine = create_async_engine(DATABASE_URL,echo=True)
    session_factory = async_sessionmaker(engine,expire_on_commit=False)
async def stop_db():
    if engine :
        await engine.dispose()

async def get_session():
    session =session_factory()
    try:
        yield session
    except Exception as error:
        logging.error(f'会话工厂获取session异常{error}')
        await session.rollback()
        raise
    finally:
        await session.close()
        logging.info("获取session成功")




