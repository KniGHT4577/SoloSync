from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user_subject
from app.db.database import get_db
from app.schemas.post import CommentCreate, PostCommentResponse, PostCreate, PostLikeResponse, PostResponse
from app.services.post_service import PostService

router = APIRouter(prefix="/posts", tags=["Posts"])


@router.post("/create", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreate,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PostResponse:
    service = PostService(db)
    try:
        return await service.create_post(current_user_id, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/feed", response_model=list[PostResponse])
async def get_feed(
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[PostResponse]:
    service = PostService(db)
    try:
        return await service.get_feed(current_user_id, limit=20)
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


@router.get("/search", response_model=list[PostResponse])
async def search_posts(
    q: str = Query(..., min_length=1, max_length=500),
    _: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[PostResponse]:
    service = PostService(db)
    return await service.search_posts(q, limit=20)


@router.get("/trending", response_model=list[PostResponse])
async def get_trending_posts(
    _: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[PostResponse]:
    service = PostService(db)
    return await service.get_trending_posts(limit=10)


@router.post("/{post_id}/like", response_model=PostLikeResponse)
async def like_post(
    post_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PostLikeResponse:
    service = PostService(db)
    try:
        return await service.like_post(post_id, current_user_id)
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


@router.post("/{post_id}/unlike", response_model=PostLikeResponse)
async def unlike_post(
    post_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PostLikeResponse:
    service = PostService(db)
    try:
        return await service.unlike_post(post_id, current_user_id)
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


@router.post("/{post_id}/comment", response_model=PostCommentResponse)
async def add_comment(
    post_id: str,
    payload: CommentCreate,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PostCommentResponse:
    service = PostService(db)
    try:
        return await service.add_comment(post_id, current_user_id, payload)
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
