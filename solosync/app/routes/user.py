from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user_subject
from app.db.database import get_db
from app.schemas.user import MessageResponse, UserResponse, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


async def get_authenticated_user(
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    service = UserService(db)
    user = await service.get_current_user(current_user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authenticated user not found",
        )
    return user


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: UserResponse = Depends(get_authenticated_user),
) -> UserResponse:
    return current_user


@router.put("/update", response_model=UserResponse)
async def update_me(
    payload: UserUpdate,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    service = UserService(db)
    try:
        user = await service.update_user(current_user_id, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.get("/search", response_model=list[UserResponse])
async def search_users(
    q: str = Query(..., min_length=1, max_length=100),
    _: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[UserResponse]:
    service = UserService(db)
    return await service.search_users(q, limit=10)


@router.get("/suggestions", response_model=list[UserResponse])
async def get_user_suggestions(
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[UserResponse]:
    service = UserService(db)
    try:
        return await service.get_user_suggestions(current_user_id, limit=10)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    _: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    service = UserService(db)
    user = await service.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.post("/{user_id}/follow", response_model=MessageResponse)
async def follow_user(
    user_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MessageResponse:
    service = UserService(db)
    try:
        message = await service.follow_user(current_user_id, user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return MessageResponse(message=message)


@router.post("/{user_id}/unfollow", response_model=MessageResponse)
async def unfollow_user(
    user_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MessageResponse:
    service = UserService(db)
    try:
        message = await service.unfollow_user(current_user_id, user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return MessageResponse(message=message)
