from typing import Any
from pydantic import BaseModel


class Apiresponse(BaseModel):
    code: int
    message: str
    data: Any
class CreateSessionRequest(BaseModel):
    nick_name: str
    nature: str
class ChatSessionResponse(BaseModel):
    session_name: str
    message: str
    nick_name: str
    nature: str
