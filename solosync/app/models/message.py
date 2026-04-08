from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class MessageDocument(BaseModel):
    id: str | None = Field(default=None, alias="_id")
    sender_id: str = Field(alias="senderId")
    receiver_id: str = Field(alias="receiverId")
    message: str = Field(min_length=1, max_length=5000)
    seen: bool = False
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="createdAt",
    )

    @field_validator("sender_id", "receiver_id")
    @classmethod
    def validate_object_id(cls, value: str) -> str:
        ObjectId(value)
        return value

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Message cannot be empty")
        return normalized_value

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    def to_mongo(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "senderId": ObjectId(self.sender_id),
            "receiverId": ObjectId(self.receiver_id),
            "message": self.message,
            "seen": self.seen,
            "createdAt": self.created_at,
        }
        if self.id:
            payload["_id"] = ObjectId(self.id)
        return payload

    @classmethod
    def from_mongo(cls, document: dict[str, Any]) -> "MessageDocument":
        mongo_document = dict(document)
        mongo_document["_id"] = str(mongo_document["_id"])
        mongo_document["senderId"] = str(mongo_document["senderId"])
        mongo_document["receiverId"] = str(mongo_document["receiverId"])
        return cls(**mongo_document)
