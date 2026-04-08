import json

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user_subject, get_subject_from_token
from app.db.database import get_database, get_db
from app.schemas.message import MessageResponse
from app.schemas.user import MessageResponse as StatusMessageResponse
from app.services.chat_service import ChatService
from app.services.rate_limit_service import rate_limiter
from app.services.realtime_service import realtime_manager

router = APIRouter(prefix="/chat", tags=["Chat"])
websocket_router = APIRouter()


@router.get("/{user_id}", response_model=list[MessageResponse])
async def get_conversation(
    user_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[MessageResponse]:
    service = ChatService(db)
    try:
        return await service.get_conversation(current_user_id, user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/{user_id}/seen", response_model=StatusMessageResponse)
async def mark_messages_seen(
    user_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StatusMessageResponse:
    service = ChatService(db)
    try:
        updated_count = await service.mark_messages_as_seen(current_user_id, user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return StatusMessageResponse(message=f"{updated_count} message(s) marked as seen")


@websocket_router.websocket("/ws/chat/{user_id}")
async def websocket_chat(websocket: WebSocket, user_id: str) -> None:
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="Missing authentication token")
        return

    try:
        current_user_id = get_subject_from_token(token)
    except ValueError:
        await websocket.close(code=1008, reason="Invalid authentication token")
        return

    if not rate_limiter.allow(f"chat_ws:user:{current_user_id}"):
        await websocket.close(code=1013, reason="Rate limit exceeded")
        return

    try:
        database = await get_database()
        chat_service = ChatService(database)
    except HTTPException:
        await websocket.close(code=1011, reason="Database unavailable")
        return

    await realtime_manager.connect(current_user_id, websocket)
    try:
        while True:
            raw_message = await websocket.receive_text()
            try:
                event = json.loads(raw_message)
                if not isinstance(event, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                event = {"type": "message", "message": raw_message}

            event_type = event.get("type")
            if event_type == "typing":
                await realtime_manager.send_to_user(
                    user_id,
                    {
                        "type": "typing",
                        "userId": current_user_id,
                    },
                )
                continue

            if event_type != "message":
                raise ValueError("Unsupported event type")

            text = event.get("message")
            if not isinstance(text, str):
                raise ValueError("Message text is required")

            message = await chat_service.create_message(current_user_id, user_id, text)
            payload = {"type": "message", **message.model_dump(by_alias=True)}
            await realtime_manager.send_to_user(current_user_id, payload)
            await realtime_manager.send_to_user(user_id, payload)
    except WebSocketDisconnect:
        realtime_manager.disconnect(current_user_id, websocket)
    except ValueError:
        realtime_manager.disconnect(current_user_id, websocket)
        await websocket.close(code=1008, reason="Invalid message payload")
