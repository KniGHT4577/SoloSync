from datetime import datetime

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.models.trip import TripDocument
from app.schemas.trip import TripCreate, TripParticipantsResponse, TripResponse, UserTripsResponse


class TripService:
    TRIP_RESPONSE_PROJECTION = {
        "creatorId": 1,
        "title": 1,
        "location": 1,
        "participants": 1,
        "startDate": 1,
        "endDate": 1,
        "createdAt": 1,
    }

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.collection = db["trips"]

    async def create_trip(self, creator_id: str, payload: TripCreate) -> TripResponse:
        trip = TripDocument(
            creatorId=creator_id,
            title=payload.title,
            description=payload.description,
            location=payload.location,
            startDate=payload.start_date,
            endDate=payload.end_date,
            budget=payload.budget,
        )
        result = await self.collection.insert_one(trip.to_mongo())
        created_trip = await self.collection.find_one(
            {"_id": result.inserted_id},
            self.TRIP_RESPONSE_PROJECTION,
        )
        if created_trip is None:
            raise ValueError("Unable to create trip")
        return self._serialize_trip(created_trip)

    async def join_trip(self, trip_id: str, user_id: str) -> TripParticipantsResponse:
        trip_object_id = self._parse_object_id(trip_id, "trip")
        user_object_id = self._parse_object_id(user_id, "user")

        existing_trip = await self.collection.find_one({"_id": trip_object_id}, {"participants": 1})
        if existing_trip is None:
            raise LookupError("Trip not found")

        normalized_user_id = str(user_object_id)
        if normalized_user_id in [str(participant_id) for participant_id in existing_trip.get("participants", [])]:
            raise ValueError("User has already joined this trip")

        await self.collection.update_one(
            {"_id": trip_object_id},
            {"$addToSet": {"participants": normalized_user_id}},
        )
        updated_trip = await self.collection.find_one({"_id": trip_object_id}, {"participants": 1})
        if updated_trip is None:
            raise LookupError("Trip not found")
        return TripParticipantsResponse(
            participantsCount=len(updated_trip.get("participants", []))
        )

    async def leave_trip(self, trip_id: str, user_id: str) -> TripParticipantsResponse:
        trip_object_id = self._parse_object_id(trip_id, "trip")
        user_object_id = self._parse_object_id(user_id, "user")

        existing_trip = await self.collection.find_one({"_id": trip_object_id}, {"participants": 1})
        if existing_trip is None:
            raise LookupError("Trip not found")

        normalized_user_id = str(user_object_id)
        if normalized_user_id not in [str(participant_id) for participant_id in existing_trip.get("participants", [])]:
            raise ValueError("User has not joined this trip")

        await self.collection.update_one(
            {"_id": trip_object_id},
            {"$pull": {"participants": normalized_user_id}},
        )
        updated_trip = await self.collection.find_one({"_id": trip_object_id}, {"participants": 1})
        if updated_trip is None:
            raise LookupError("Trip not found")
        return TripParticipantsResponse(
            participantsCount=len(updated_trip.get("participants", []))
        )

    async def list_trips(
        self,
        location: str | None = None,
        budget: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        sort_by: str = "latest",
        limit: int = 20,
    ) -> list[TripResponse]:
        filters: dict = {}
        if location:
            filters["location"] = {"$regex": f"^{location.strip()}$", "$options": "i"}
        if budget:
            filters["budget"] = {"$regex": f"^{budget.strip()}$", "$options": "i"}
        if start_date:
            filters.setdefault("startDate", {})
            filters["startDate"]["$gte"] = start_date
        if end_date:
            filters.setdefault("endDate", {})
            filters["endDate"]["$lte"] = end_date

        trips: list[TripResponse] = []
        if sort_by == "most_participants":
            pipeline = [
                {"$match": filters},
                {
                    "$addFields": {
                        "participantsCount": {"$size": {"$ifNull": ["$participants", []]}}
                    }
                },
                {"$sort": {"participantsCount": -1, "createdAt": -1}},
                {"$limit": limit},
                {"$project": {**self.TRIP_RESPONSE_PROJECTION, "participantsCount": 0}},
            ]
            async for trip in self.collection.aggregate(pipeline):
                trips.append(self._serialize_trip(trip))
            return trips

        cursor = (
            self.collection.find(filters, self.TRIP_RESPONSE_PROJECTION)
            .sort("createdAt", DESCENDING)
            .limit(limit)
        )
        async for trip in cursor:
            trips.append(self._serialize_trip(trip))
        return trips

    async def get_user_trips(self, user_id: str, limit: int = 20) -> UserTripsResponse:
        user_object_id = self._parse_object_id(user_id, "user")
        normalized_user_id = str(user_object_id)

        created_trips: list[TripResponse] = []
        created_cursor = (
            self.collection.find({"creatorId": user_object_id}, self.TRIP_RESPONSE_PROJECTION)
            .sort("createdAt", DESCENDING)
            .limit(limit)
        )
        async for trip in created_cursor:
            created_trips.append(self._serialize_trip(trip))

        joined_trips: list[TripResponse] = []
        joined_cursor = (
            self.collection.find(
                {
                    "participants": normalized_user_id,
                    "creatorId": {"$ne": user_object_id},
                },
                self.TRIP_RESPONSE_PROJECTION,
            )
            .sort("createdAt", DESCENDING)
            .limit(limit)
        )
        async for trip in joined_cursor:
            joined_trips.append(self._serialize_trip(trip))

        return UserTripsResponse(createdTrips=created_trips, joinedTrips=joined_trips)

    def _serialize_trip(self, document: dict) -> TripResponse:
        return TripResponse(
            id=str(document["_id"]),
            creatorId=str(document["creatorId"]),
            title=document["title"],
            location=document["location"],
            participantsCount=len(document.get("participants", [])),
            startDate=document["startDate"],
            endDate=document["endDate"],
        )

    def _parse_object_id(self, value: str, label: str) -> ObjectId:
        try:
            return ObjectId(value)
        except InvalidId as exc:
            raise ValueError(f"Invalid {label} id") from exc
