from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    id: str
    user_id: str = Field(alias="userId")
    sender_id: str = Field(alias="senderId")
    type: str
    post_id: str | None = Field(default=None, alias="postId")
    read: bool = False
    created_at: datetime = Field(alias="createdAt")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
