from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.models.notification import NotificationDocument
from app.schemas.notification import NotificationResponse
from app.services.realtime_service import realtime_manager


class NotificationService:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.collection = db["notifications"]

    async def create_notification(
        self,
        user_id: str,
        sender_id: str,
        notification_type: str,
        post_id: str | None = None,
    ) -> NotificationResponse | None:
        if user_id == sender_id:
            return None

        notification = NotificationDocument(
            userId=user_id,
            senderId=sender_id,
            type=notification_type,
            postId=post_id,
        )
        result = await self.collection.insert_one(notification.to_mongo())
        created_notification = await self.collection.find_one({"_id": result.inserted_id})
        if created_notification is None:
            raise ValueError("Unable to create notification")
        serialized_notification = self._serialize_notification(created_notification)
        await realtime_manager.send_to_user(
            user_id,
            {
                "type": "notification",
                "message": self._build_notification_message(notification_type),
                "notification": serialized_notification.model_dump(by_alias=True),
            },
        )
        return serialized_notification

    async def get_notifications(self, user_id: str, limit: int = 20) -> list[NotificationResponse]:
        notifications: list[NotificationResponse] = []
        cursor = (
            self.collection.find({"userId": self._to_object_id(user_id)})
            .sort("createdAt", DESCENDING)
            .limit(limit)
        )
        async for notification in cursor:
            notifications.append(self._serialize_notification(notification))
        return notifications

    async def mark_all_as_read(self, user_id: str) -> int:
        result = await self.collection.update_many(
            {"userId": self._to_object_id(user_id), "read": False},
            {"$set": {"read": True}},
        )
        return result.modified_count

    def _serialize_notification(self, document: dict) -> NotificationResponse:
        return NotificationResponse(
            id=str(document["_id"]),
            userId=str(document["userId"]),
            senderId=str(document["senderId"]),
            type=document["type"],
            postId=str(document["postId"]) if document.get("postId") is not None else None,
            read=document.get("read", False),
            createdAt=document["createdAt"],
        )

    def _to_object_id(self, value: str):
        from bson import ObjectId
        from bson.errors import InvalidId

        try:
            return ObjectId(value)
        except InvalidId as exc:
            raise ValueError("Invalid user id") from exc

    def _build_notification_message(self, notification_type: str) -> str:
        if notification_type == "follow":
            return "New follower"
        if notification_type == "like":
            return "New like"
        if notification_type == "comment":
            return "New comment"
        return "New notification"
