"""Pydantic schemas."""

from app.schemas.notification import NotificationResponse
from app.schemas.message import MessageResponse as ChatMessageResponse
from app.schemas.post import (
    CommentCreate,
    PostCommentResponse,
    PostCreate,
    PostLikeResponse,
    PostResponse,
)
from app.schemas.trip import TripCreate, TripParticipantsResponse, TripResponse, UserTripsResponse
from app.schemas.user import (
    AuthResponse,
    MessageResponse as UserMessageResponse,
    TokenResponse,
    UserCreate,
    UserLoginRequest,
    UserResponse,
    UserUpdate,
)

__all__ = [
    "AuthResponse",
    "ChatMessageResponse",
    "CommentCreate",
    "NotificationResponse",
    "PostCommentResponse",
    "PostCreate",
    "PostLikeResponse",
    "PostResponse",
    "TokenResponse",
    "TripCreate",
    "TripParticipantsResponse",
    "TripResponse",
    "UserTripsResponse",
    "UserMessageResponse",
    "UserCreate",
    "UserLoginRequest",
    "UserResponse",
    "UserUpdate",
]
