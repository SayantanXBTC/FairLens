"""
POST /api/v1/chat
  Ask Gemini a question about a completed audit's bias results.
  Accepts and returns the full conversation history for multi-turn dialogue.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.models.schemas import ChatMessage, ChatRequest, ChatResponse
from app.services.chat_service import answer_question

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """Return a Gemini answer grounded in the audit's bias metrics and SHAP data."""
    try:
        reply = answer_question(
            audit_id=req.audit_id,
            domain=req.domain,
            message=req.message,
            history=req.history,
        )
    except Exception as exc:
        logger.error(f"Chat endpoint error for {req.audit_id}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc

    updated_history = list(req.history) + [
        ChatMessage(role="user",      content=req.message),
        ChatMessage(role="assistant", content=reply),
    ]

    return ChatResponse(reply=reply, history=updated_history)
