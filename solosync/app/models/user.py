from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserDocument(BaseModel):
    id: str | None = Field(default=None, alias="_id")
    name: str
    email: EmailStr
    password: str
    bio: str = ""
    interests: list[str] = Field(default_factory=list)
    profile_pic: str | None = Field(default=None, alias="profilePic")
    followers: list[str] = Field(default_factory=list)
    following: list[str] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="createdAt",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="updatedAt",
    )

    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
    )

    def to_mongo(self) -> dict[str, Any]:
        payload = self.model_dump(by_alias=True, exclude={"id"})
        if self.id:
            payload["_id"] = ObjectId(self.id)
        return payload

    @classmethod
    def from_mongo(cls, document: dict[str, Any]) -> "UserDocument":
        mongo_document = dict(document)
        mongo_document["_id"] = str(mongo_document["_id"])
        return cls(**mongo_document)
