from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PostCommentDocument(BaseModel):
    user_id: str = Field(alias="userId")
    text: str = Field(min_length=1, max_length=1000)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="createdAt",
    )

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        ObjectId(value)
        return value

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Comment text cannot be empty")
        return normalized_value

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    def to_mongo(self) -> dict[str, Any]:
        return {
            "userId": ObjectId(self.user_id),
            "text": self.text,
            "createdAt": self.created_at,
        }


class PostDocument(BaseModel):
    id: str | None = Field(default=None, alias="_id")
    user_id: str = Field(alias="userId")
    content: str = Field(min_length=1, max_length=5000)
    image: str | None = None
    likes: list[str] = Field(default_factory=list)
    comments: list[PostCommentDocument] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="createdAt",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="updatedAt",
    )

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        ObjectId(value)
        return value

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Post content cannot be empty")
        return normalized_value

    @field_validator("image")
    @classmethod
    def normalize_image(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized_value = value.strip()
        return normalized_value or None

    @field_validator("likes")
    @classmethod
    def validate_likes(cls, value: list[str]) -> list[str]:
        normalized_likes: list[str] = []
        seen: set[str] = set()
        for user_id in value:
            ObjectId(user_id)
            normalized_user_id = str(user_id)
            if normalized_user_id not in seen:
                normalized_likes.append(normalized_user_id)
                seen.add(normalized_user_id)
        return normalized_likes

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    def to_mongo(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "userId": ObjectId(self.user_id),
            "content": self.content,
            "image": self.image,
            "likes": [ObjectId(user_id) for user_id in self.likes],
            "comments": [comment.to_mongo() for comment in self.comments],
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }
        if self.id:
            payload["_id"] = ObjectId(self.id)
        return payload

    @classmethod
    def from_mongo(cls, document: dict[str, Any]) -> "PostDocument":
        mongo_document = dict(document)
        mongo_document["_id"] = str(mongo_document["_id"])
        mongo_document["userId"] = str(mongo_document["userId"])
        mongo_document["likes"] = [str(user_id) for user_id in mongo_document.get("likes", [])]
        mongo_document["comments"] = [
            {
                "userId": str(comment["userId"]),
                "text": comment["text"],
                "createdAt": comment["createdAt"],
            }
            for comment in mongo_document.get("comments", [])
        ]
        return cls(**mongo_document)
