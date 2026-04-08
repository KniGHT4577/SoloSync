from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.models.post import PostCommentDocument, PostDocument
from app.services.notification_service import NotificationService
from app.schemas.post import CommentCreate, PostCommentResponse, PostCreate, PostLikeResponse, PostResponse


class PostService:
    POST_RESPONSE_PROJECTION = {
        "userId": 1,
        "content": 1,
        "image": 1,
        "likes": 1,
        "comments": 1,
        "createdAt": 1,
    }

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.collection = db["posts"]
        self.users_collection = db["users"]
        self.notification_service = NotificationService(db)

    async def create_post(self, user_id: str, payload: PostCreate) -> PostResponse:
        post = PostDocument(
            userId=user_id,
            content=payload.content,
            image=payload.image,
            likes=[],
            comments=[],
        )
        result = await self.collection.insert_one(post.to_mongo())
        created_post = await self.collection.find_one(
            {"_id": result.inserted_id},
            self.POST_RESPONSE_PROJECTION,
        )
        if created_post is None:
            raise ValueError("Unable to create post")
        return self._serialize_post(created_post)

    async def like_post(self, post_id: str, user_id: str) -> PostLikeResponse:
        object_id = self._parse_object_id(post_id)
        existing_post = await self.collection.find_one({"_id": object_id}, {"likes": 1, "userId": 1})
        if existing_post is None:
            raise LookupError("Post not found")

        normalized_user_id = str(user_id)
        if normalized_user_id in [str(liked_user_id) for liked_user_id in existing_post.get("likes", [])]:
            raise ValueError("User has already liked this post")

        await self.collection.update_one(
            {"_id": object_id},
            {
                "$addToSet": {"likes": normalized_user_id},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        post_owner_id = existing_post.get("userId")
        if post_owner_id is not None:
            await self.notification_service.create_notification(
                user_id=str(post_owner_id),
                sender_id=normalized_user_id,
                notification_type="like",
                post_id=str(object_id),
            )
        updated_post = await self.collection.find_one({"_id": object_id}, {"likes": 1})
        if updated_post is None:
            raise LookupError("Post not found")
        return PostLikeResponse(likesCount=len(updated_post.get("likes", [])))

    async def unlike_post(self, post_id: str, user_id: str) -> PostLikeResponse:
        object_id = self._parse_object_id(post_id)
        existing_post = await self.collection.find_one({"_id": object_id}, {"likes": 1})
        if existing_post is None:
            raise LookupError("Post not found")

        await self.collection.update_one(
            {"_id": object_id},
            {
                "$pull": {"likes": str(user_id)},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        updated_post = await self.collection.find_one({"_id": object_id}, {"likes": 1})
        if updated_post is None:
            raise LookupError("Post not found")
        return PostLikeResponse(likesCount=len(updated_post.get("likes", [])))

    async def add_comment(
        self,
        post_id: str,
        user_id: str,
        payload: CommentCreate,
    ) -> PostCommentResponse:
        object_id = self._parse_object_id(post_id)
        existing_post = await self.collection.find_one({"_id": object_id}, {"comments": 1, "userId": 1})
        if existing_post is None:
            raise LookupError("Post not found")

        comment = PostCommentDocument(userId=user_id, text=payload.text)
        await self.collection.update_one(
            {"_id": object_id},
            {
                "$push": {"comments": comment.to_mongo()},
                "$set": {"updatedAt": datetime.now(timezone.utc)},
            },
        )
        post_owner_id = existing_post.get("userId")
        if post_owner_id is not None:
            await self.notification_service.create_notification(
                user_id=str(post_owner_id),
                sender_id=str(user_id),
                notification_type="comment",
                post_id=str(object_id),
            )
        updated_post = await self.collection.find_one({"_id": object_id}, {"comments": 1})
        if updated_post is None:
            raise LookupError("Post not found")
        return PostCommentResponse(commentsCount=len(updated_post.get("comments", [])))

    async def get_feed(self, current_user_id: str, limit: int = 20) -> list[PostResponse]:
        current_user_object_id = self._parse_object_id(current_user_id)
        current_user = await self.users_collection.find_one(
            {"_id": current_user_object_id},
            {"following": 1},
        )
        if current_user is None:
            raise LookupError("Current user not found")

        author_ids = {current_user_object_id}
        for followed_user_id in current_user.get("following", []):
            try:
                author_ids.add(ObjectId(str(followed_user_id)))
            except InvalidId:
                continue

        posts: list[PostResponse] = []
        cursor = (
            self.collection.find(
                {"userId": {"$in": list(author_ids)}},
                self.POST_RESPONSE_PROJECTION,
            )
            .sort("createdAt", DESCENDING)
            .limit(limit)
        )

        async for post in cursor:
            posts.append(self._serialize_post(post))
        return posts

    async def search_posts(self, query: str, limit: int = 20) -> list[PostResponse]:
        sanitized_query = query.strip()
        if not sanitized_query:
            return []

        posts: list[PostResponse] = []
        cursor = (
            self.collection.find(
                {"content": {"$regex": sanitized_query, "$options": "i"}},
                self.POST_RESPONSE_PROJECTION,
            )
            .sort("createdAt", DESCENDING)
            .limit(limit)
        )
        async for post in cursor:
            posts.append(self._serialize_post(post))
        return posts

    async def get_trending_posts(self, limit: int = 10) -> list[PostResponse]:
        posts: list[PostResponse] = []
        pipeline = [
            {
                "$addFields": {
                    "likesCount": {"$size": {"$ifNull": ["$likes", []]}},
                    "commentsCount": {"$size": {"$ifNull": ["$comments", []]}},
                }
            },
            {
                "$addFields": {
                    "trendingScore": {"$add": ["$likesCount", "$commentsCount"]}
                }
            },
            {"$sort": {"trendingScore": -1, "createdAt": -1}},
            {"$limit": limit},
            {"$project": {**self.POST_RESPONSE_PROJECTION, "likesCount": 0, "commentsCount": 0, "trendingScore": 0}},
        ]

        async for post in self.collection.aggregate(pipeline):
            posts.append(self._serialize_post(post))
        return posts

    def _serialize_post(self, document: dict) -> PostResponse:
        return PostResponse(
            id=str(document["_id"]),
            userId=str(document["userId"]),
            content=document["content"],
            image=document.get("image"),
            likesCount=len(document.get("likes", [])),
            commentsCount=len(document.get("comments", [])),
            createdAt=document["createdAt"],
        )

    def _parse_object_id(self, post_id: str) -> ObjectId:
        try:
            return ObjectId(post_id)
        except InvalidId as exc:
            raise ValueError("Invalid post id") from exc
