import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agent.agent import run_agent
from agent.memory import load_history
from routers.auth import DEMO_EMAIL, get_current_user

router = APIRouter()
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


@router.get("/history")
def chat_history(current_user=Depends(get_current_user)):
    is_demo = current_user.email == DEMO_EMAIL
    return {
        "shared_demo": is_demo,
        "messages": [] if is_demo else load_history(current_user.id, limit=100),
    }


@router.post("/chat")
def chat(request: ChatRequest, current_user=Depends(get_current_user)):
    try:
        response = run_agent(
            current_user.id, request.message, persist_history=current_user.email != DEMO_EMAIL
        )
        return {"response": response}
    except Exception:
        logger.exception("Chat request failed")
        raise HTTPException(status_code=500, detail="Chat is temporarily unavailable")
