from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user_subject
from app.db.database import get_db
from app.schemas.notification import NotificationResponse
from app.schemas.user import MessageResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationResponse])
async def get_notifications(
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[NotificationResponse]:
    service = NotificationService(db)
    try:
        return await service.get_notifications(current_user_id, limit=20)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/read", response_model=MessageResponse)
async def mark_notifications_read(
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MessageResponse:
    service = NotificationService(db)
    try:
        updated_count = await service.mark_all_as_read(current_user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return MessageResponse(message=f"{updated_count} notification(s) marked as read")
