from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TripDocument(BaseModel):
    id: str | None = Field(default=None, alias="_id")
    creator_id: str = Field(alias="creatorId")
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    location: str = Field(min_length=1, max_length=200)
    start_date: datetime = Field(alias="startDate")
    end_date: datetime = Field(alias="endDate")
    budget: str = Field(min_length=1, max_length=100)
    participants: list[str] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        alias="createdAt",
    )

    @field_validator("creator_id")
    @classmethod
    def validate_creator_id(cls, value: str) -> str:
        ObjectId(value)
        return value

    @field_validator("title", "description", "location", "budget")
    @classmethod
    def normalize_text_fields(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Field cannot be empty")
        return normalized_value

    @field_validator("participants")
    @classmethod
    def validate_participants(cls, value: list[str]) -> list[str]:
        normalized_participants: list[str] = []
        seen: set[str] = set()
        for participant_id in value:
            ObjectId(participant_id)
            normalized_participant_id = str(participant_id)
            if normalized_participant_id not in seen:
                normalized_participants.append(normalized_participant_id)
                seen.add(normalized_participant_id)
        return normalized_participants

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, value: datetime, info) -> datetime:
        start_date = info.data.get("start_date")
        if start_date and value < start_date:
            raise ValueError("endDate must be greater than or equal to startDate")
        return value

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    def model_post_init(self, __context: Any) -> None:
        creator_id = str(self.creator_id)
        if creator_id not in self.participants:
            self.participants.append(creator_id)

    def to_mongo(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "creatorId": ObjectId(self.creator_id),
            "title": self.title,
            "description": self.description,
            "location": self.location,
            "startDate": self.start_date,
            "endDate": self.end_date,
            "budget": self.budget,
            "participants": [ObjectId(user_id) for user_id in self.participants],
            "createdAt": self.created_at,
        }
        if self.id:
            payload["_id"] = ObjectId(self.id)
        return payload

    @classmethod
    def from_mongo(cls, document: dict[str, Any]) -> "TripDocument":
        mongo_document = dict(document)
        mongo_document["_id"] = str(mongo_document["_id"])
        mongo_document["creatorId"] = str(mongo_document["creatorId"])
        mongo_document["participants"] = [
            str(participant_id) for participant_id in mongo_document.get("participants", [])
        ]
        return cls(**mongo_document)
