from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class NotificationDocument(BaseModel):
    id: str | None = Field(default=None, alias="_id")
    user_id: str = Field(alias="userId")
    sender_id: str = Field(alias="senderId")
    type: str = Field(min_length=1, max_length=50)
    post_id: str | None = Field(default=None, alias="postId")
    read: bool = False
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="createdAt",
    )

    @field_validator("user_id", "sender_id")
    @classmethod
    def validate_required_object_ids(cls, value: str) -> str:
        ObjectId(value)
        return value

    @field_validator("post_id")
    @classmethod
    def validate_optional_post_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        ObjectId(value)
        return value

    @field_validator("type")
    @classmethod
    def normalize_type(cls, value: str) -> str:
        normalized_value = value.strip().lower()
        if normalized_value not in {"follow", "like", "comment"}:
            raise ValueError("Notification type must be follow, like, or comment")
        return normalized_value

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    def to_mongo(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "userId": ObjectId(self.user_id),
            "senderId": ObjectId(self.sender_id),
            "type": self.type,
            "read": self.read,
            "createdAt": self.created_at,
        }
        if self.post_id:
            payload["postId"] = ObjectId(self.post_id)
        if self.id:
            payload["_id"] = ObjectId(self.id)
        return payload

    @classmethod
    def from_mongo(cls, document: dict[str, Any]) -> "NotificationDocument":
        mongo_document = dict(document)
        mongo_document["_id"] = str(mongo_document["_id"])
        mongo_document["userId"] = str(mongo_document["userId"])
        mongo_document["senderId"] = str(mongo_document["senderId"])
        if mongo_document.get("postId") is not None:
            mongo_document["postId"] = str(mongo_document["postId"])
        return cls(**mongo_document)
