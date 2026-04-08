from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import UserDocument
from app.services.notification_service import NotificationService
from app.schemas.user import UserCreate, UserResponse, UserUpdate


class UserService:
    SAFE_USER_PROJECTION = {"password": 0}
    USER_RESPONSE_PROJECTION = {
        "name": 1,
        "email": 1,
        "bio": 1,
        "interests": 1,
        "profilePic": 1,
        "followers": 1,
        "following": 1,
        "password": 0,
    }

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.collection = db["users"]
        self.notification_service = NotificationService(db)

    async def create_user(self, payload: UserCreate) -> UserResponse:
        existing_user = await self.collection.find_one({"email": payload.email})
        if existing_user is not None:
            raise ValueError("A user with this email already exists")

        user = UserDocument(
            name=payload.name,
            email=payload.email,
            password=hash_password(payload.password),
        )
        try:
            result = await self.collection.insert_one(user.to_mongo())
        except DuplicateKeyError as exc:
            raise ValueError("A user with this email already exists") from exc

        created_user = await self.collection.find_one(
            {"_id": result.inserted_id},
            self.USER_RESPONSE_PROJECTION,
        )
        if created_user is None:
            raise ValueError("Unable to create user")
        return self._serialize_user(created_user)

    async def authenticate_user(self, email: str, password: str) -> str | None:
        user = await self.collection.find_one({"email": email})
        if user is None or not verify_password(password, user["password"]):
            return None
        return create_access_token(subject=str(user["_id"]))

    async def get_users(self) -> list[UserResponse]:
        users: list[UserResponse] = []
        async for user in self.collection.find({}, self.USER_RESPONSE_PROJECTION):
            users.append(self._serialize_user(user))
        return users

    async def search_users(self, query: str, limit: int = 10) -> list[UserResponse]:
        sanitized_query = query.strip()
        if not sanitized_query:
            return []

        users: list[UserResponse] = []
        pipeline = [
            {
                "$match": {
                    "$or": [
                        {"name": {"$regex": sanitized_query, "$options": "i"}},
                        {"email": {"$regex": sanitized_query, "$options": "i"}},
                        {"interests": {"$regex": sanitized_query, "$options": "i"}},
                    ]
                }
            },
            {
                "$addFields": {
                    "followersCount": {
                        "$size": {"$ifNull": ["$followers", []]}
                    }
                }
            },
            {"$sort": {"followersCount": -1, "name": 1}},
            {"$limit": limit},
            {"$project": {**self.USER_RESPONSE_PROJECTION, "followersCount": 0}},
        ]

        async for user in self.collection.aggregate(pipeline):
            users.append(self._serialize_user(user))
        return users

    async def get_current_user(self, user_id: str) -> UserResponse | None:
        return await self.get_user_by_id(user_id)

    async def get_user_suggestions(self, user_id: str, limit: int = 10) -> list[UserResponse]:
        current_object_id = self._parse_object_id(user_id)
        current_user = await self.collection.find_one(
            {"_id": current_object_id},
            {"interests": 1, "following": 1},
        )
        if current_user is None:
            raise LookupError("Current user not found")

        excluded_ids = {str(current_object_id)}
        excluded_ids.update(str(followed_id) for followed_id in current_user.get("following", []))

        interests = [interest for interest in current_user.get("interests", []) if isinstance(interest, str)]
        match_filter: dict = {
            "_id": {"$nin": [ObjectId(excluded_id) for excluded_id in excluded_ids]},
        }
        if interests:
            match_filter["interests"] = {"$in": interests}

        pipeline = [
            {"$match": match_filter},
            {
                "$addFields": {
                    "sharedInterestsCount": {
                        "$size": {
                            "$setIntersection": [
                                {"$ifNull": ["$interests", []]},
                                interests,
                            ]
                        }
                    },
                    "followersCount": {
                        "$size": {"$ifNull": ["$followers", []]}
                    },
                }
            },
            {"$sort": {"sharedInterestsCount": -1, "followersCount": -1, "name": 1}},
            {"$limit": limit},
            {"$project": {**self.USER_RESPONSE_PROJECTION, "sharedInterestsCount": 0, "followersCount": 0}},
        ]

        users: list[UserResponse] = []
        async for user in self.collection.aggregate(pipeline):
            users.append(self._serialize_user(user))
        return users

    async def get_user_by_id(self, user_id: str) -> UserResponse | None:
        try:
            object_id = ObjectId(user_id)
        except InvalidId:
            return None

        user = await self.collection.find_one({"_id": object_id}, self.USER_RESPONSE_PROJECTION)
        if user is None:
            return None
        return self._serialize_user(user)

    async def update_user(self, user_id: str, payload: UserUpdate) -> UserResponse | None:
        try:
            object_id = ObjectId(user_id)
        except InvalidId:
            return None

        updates = payload.model_dump(
            exclude_none=True,
            by_alias=True,
        )
        if not updates:
            existing_user = await self.collection.find_one(
                {"_id": object_id},
                self.USER_RESPONSE_PROJECTION,
            )
            return self._serialize_user(existing_user) if existing_user else None

        if "email" in updates:
            existing_user = await self.collection.find_one(
                {"email": updates["email"], "_id": {"$ne": object_id}}
            )
            if existing_user is not None:
                raise ValueError("A user with this email already exists")

        updates["updatedAt"] = datetime.now(timezone.utc)

        try:
            await self.collection.update_one({"_id": object_id}, {"$set": updates})
        except DuplicateKeyError as exc:
            raise ValueError("A user with this email already exists") from exc

        updated_user = await self.collection.find_one(
            {"_id": object_id},
            self.USER_RESPONSE_PROJECTION,
        )
        if updated_user is None:
            return None
        return self._serialize_user(updated_user)

    async def follow_user(self, current_user_id: str, target_user_id: str) -> str:
        current_object_id = self._parse_object_id(current_user_id)
        target_object_id = self._parse_object_id(target_user_id)

        if current_object_id == target_object_id:
            raise ValueError("A user cannot follow themselves")

        current_user = await self.collection.find_one({"_id": current_object_id}, {"_id": 1})
        if current_user is None:
            raise LookupError("Current user not found")

        target_user = await self.collection.find_one({"_id": target_object_id}, {"_id": 1})
        if target_user is None:
            raise LookupError("Target user not found")

        await self.collection.update_one(
            {"_id": current_object_id},
            {
                "$addToSet": {"following": str(target_object_id)},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        await self.collection.update_one(
            {"_id": target_object_id},
            {
                "$addToSet": {"followers": str(current_object_id)},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        await self.notification_service.create_notification(
            user_id=str(target_object_id),
            sender_id=str(current_object_id),
            notification_type="follow",
        )
        return "User followed successfully"

    async def unfollow_user(self, current_user_id: str, target_user_id: str) -> str:
        current_object_id = self._parse_object_id(current_user_id)
        target_object_id = self._parse_object_id(target_user_id)

        if current_object_id == target_object_id:
            raise ValueError("A user cannot unfollow themselves")

        current_user = await self.collection.find_one({"_id": current_object_id}, {"_id": 1})
        if current_user is None:
            raise LookupError("Current user not found")

        target_user = await self.collection.find_one({"_id": target_object_id}, {"_id": 1})
        if target_user is None:
            raise LookupError("Target user not found")

        await self.collection.update_one(
            {"_id": current_object_id},
            {
                "$pull": {"following": str(target_object_id)},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        await self.collection.update_one(
            {"_id": target_object_id},
            {
                "$pull": {"followers": str(current_object_id)},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        return "User unfollowed successfully"

    def _serialize_user(self, document: dict) -> UserResponse:
        return UserResponse(
            id=str(document["_id"]),
            name=document["name"],
            email=document["email"],
            bio=document.get("bio", ""),
            interests=document.get("interests", []),
            profilePic=document.get("profilePic"),
            followersCount=len(document.get("followers", [])),
            followingCount=len(document.get("following", [])),
        )

    def _parse_object_id(self, user_id: str) -> ObjectId:
        try:
            return ObjectId(user_id)
        except InvalidId as exc:
            raise ValueError("Invalid user id") from exc
