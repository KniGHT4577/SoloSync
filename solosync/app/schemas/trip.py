from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TripCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    location: str = Field(min_length=1, max_length=200)
    start_date: datetime = Field(alias="startDate")
    end_date: datetime = Field(alias="endDate")
    budget: str = Field(min_length=1, max_length=100)

    @field_validator("title", "description", "location", "budget")
    @classmethod
    def normalize_text_fields(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Field cannot be empty")
        return normalized_value

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, value: datetime, info) -> datetime:
        start_date = info.data.get("start_date")
        if start_date and value < start_date:
            raise ValueError("endDate must be greater than or equal to startDate")
        return value

    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class TripResponse(BaseModel):
    id: str
    creator_id: str = Field(alias="creatorId")
    title: str
    location: str
    participants_count: int = Field(alias="participantsCount", ge=0)
    start_date: datetime = Field(alias="startDate")
    end_date: datetime = Field(alias="endDate")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class TripParticipantsResponse(BaseModel):
    participants_count: int = Field(alias="participantsCount", ge=0)

    model_config = ConfigDict(populate_by_name=True)


class UserTripsResponse(BaseModel):
    created_trips: list[TripResponse] = Field(default_factory=list, alias="createdTrips")
    joined_trips: list[TripResponse] = Field(default_factory=list, alias="joinedTrips")

    model_config = ConfigDict(populate_by_name=True)
