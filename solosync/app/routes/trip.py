from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user_subject
from app.db.database import get_db
from app.schemas.trip import TripCreate, TripParticipantsResponse, TripResponse, UserTripsResponse
from app.services.trip_service import TripService

router = APIRouter(prefix="/trips", tags=["Trips"])


@router.get("/me", response_model=UserTripsResponse)
async def get_my_trips(
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserTripsResponse:
    service = TripService(db)
    try:
        return await service.get_user_trips(current_user_id, limit=20)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[TripResponse])
async def list_trips(
    location: str | None = Query(default=None, min_length=1, max_length=200),
    budget: str | None = Query(default=None, min_length=1, max_length=100),
    start_date: datetime | None = Query(default=None, alias="startDate"),
    end_date: datetime | None = Query(default=None, alias="endDate"),
    sort_by: str = Query(default="latest", alias="sortBy"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[TripResponse]:
    if sort_by not in {"latest", "most_participants"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="sortBy must be 'latest' or 'most_participants'",
        )
    service = TripService(db)
    return await service.list_trips(
        location=location,
        budget=budget,
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
        limit=20,
    )


@router.post("/create", response_model=TripResponse, status_code=status.HTTP_201_CREATED)
async def create_trip(
    payload: TripCreate,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TripResponse:
    service = TripService(db)
    try:
        return await service.create_trip(current_user_id, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/{trip_id}/join", response_model=TripParticipantsResponse)
async def join_trip(
    trip_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TripParticipantsResponse:
    service = TripService(db)
    try:
        return await service.join_trip(trip_id, current_user_id)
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


@router.post("/{trip_id}/leave", response_model=TripParticipantsResponse)
async def leave_trip(
    trip_id: str,
    current_user_id: str = Depends(get_current_user_subject),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TripParticipantsResponse:
    service = TripService(db)
    try:
        return await service.leave_trip(trip_id, current_user_id)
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
