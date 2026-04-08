from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING

from app.models.message import MessageDocument
from app.schemas.message import MessageResponse


class ChatService:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.collection = db["messages"]

    async def get_conversation(self, current_user_id: str, other_user_id: str) -> list[MessageResponse]:
        current_object_id = self._parse_object_id(current_user_id)
        other_object_id = self._parse_object_id(other_user_id)

        cursor = (
            self.collection.find(
                {
                    "$or": [
                        {"senderId": current_object_id, "receiverId": other_object_id},
                        {"senderId": other_object_id, "receiverId": current_object_id},
                    ]
                }
            )
            .sort("createdAt", ASCENDING)
        )

        messages: list[MessageResponse] = []
        async for message in cursor:
            messages.append(self._serialize_message(message))
        return messages

    async def create_message(self, sender_id: str, receiver_id: str, text: str) -> MessageResponse:
        sender_object_id = self._parse_object_id(sender_id)
        receiver_object_id = self._parse_object_id(receiver_id)

        message = MessageDocument(
            senderId=str(sender_object_id),
            receiverId=str(receiver_object_id),
            message=text,
        )
        result = await self.collection.insert_one(message.to_mongo())
        created_message = await self.collection.find_one({"_id": result.inserted_id})
        if created_message is None:
            raise ValueError("Unable to store message")
        return self._serialize_message(created_message)

    async def mark_messages_as_seen(self, current_user_id: str, other_user_id: str) -> int:
        current_object_id = self._parse_object_id(current_user_id)
        other_object_id = self._parse_object_id(other_user_id)

        result = await self.collection.update_many(
            {
                "receiverId": current_object_id,
                "senderId": other_object_id,
                "seen": False,
            },
            {"$set": {"seen": True}},
        )
        return result.modified_count

    def _serialize_message(self, document: dict) -> MessageResponse:
        return MessageResponse(
            id=str(document["_id"]),
            senderId=str(document["senderId"]),
            receiverId=str(document["receiverId"]),
            message=document["message"],
            seen=document.get("seen", False),
            createdAt=document["createdAt"],
        )

    def _parse_object_id(self, user_id: str) -> ObjectId:
        try:
            return ObjectId(user_id)
        except InvalidId as exc:
            raise ValueError("Invalid user id") from exc
