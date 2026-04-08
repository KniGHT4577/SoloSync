from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PostCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    image: str | None = Field(default=None, max_length=500)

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

    model_config = ConfigDict(extra="forbid")


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Comment text cannot be empty")
        return normalized_value

    model_config = ConfigDict(extra="forbid")


class PostResponse(BaseModel):
    id: str
    user_id: str = Field(alias="userId")
    content: str
    image: str | None = None
    likes_count: int = Field(default=0, alias="likesCount", ge=0)
    comments_count: int = Field(default=0, alias="commentsCount", ge=0)
    created_at: datetime = Field(alias="createdAt")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class PostLikeResponse(BaseModel):
    likes_count: int = Field(alias="likesCount", ge=0)

    model_config = ConfigDict(populate_by_name=True)


class PostCommentResponse(BaseModel):
    comments_count: int = Field(alias="commentsCount", ge=0)

    model_config = ConfigDict(populate_by_name=True)
