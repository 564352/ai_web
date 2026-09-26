from fastapi.encoders import jsonable_encoder
from fastapi import Depends, APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import AiPreset
from app.schemas import Apiresponse
from app.db import get_session
routers =APIRouter()
@routers.get("/role/list",summary="获取人物性格")
async def get_preset(session: AsyncSession = Depends(get_session)):
    #查询人物列表
    res = await session.execute(select(AiPreset).order_by(AiPreset.sort_order))
    preset = res.scalars().all()
    #将查到的数据转化为json
    json_preset = jsonable_encoder(preset)
    return Apiresponse(code=200, message="获取成功",data=json_preset)

