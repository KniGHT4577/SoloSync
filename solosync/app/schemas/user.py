from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("Name cannot be empty")
        return normalized_value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> EmailStr:
        return EmailStr(value.lower())

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        normalized_value = value.strip()
        if len(normalized_value) < 6:
            raise ValueError("Password must be at least 6 characters long")

        has_upper = any(character.isupper() for character in normalized_value)
        has_lower = any(character.islower() for character in normalized_value)
        has_digit = any(character.isdigit() for character in normalized_value)
        if not (has_upper and has_lower and has_digit):
            raise ValueError(
                "Password must include at least one uppercase letter, one lowercase letter, and one number"
            )
        return normalized_value

    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class UserUpdate(BaseModel):
    bio: str | None = Field(default=None, max_length=500)
    interests: list[str] | None = Field(default=None, max_length=20)
    profile_pic: str | None = Field(default=None, alias="profilePic", max_length=500)

    @field_validator("bio")
    @classmethod
    def normalize_bio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @field_validator("interests")
    @classmethod
    def normalize_interests(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized_interests = [interest.strip() for interest in value if interest.strip()]
        if len(normalized_interests) != len(set(interest.lower() for interest in normalized_interests)):
            raise ValueError("Interests must be unique")
        return normalized_interests

    @field_validator("profile_pic")
    @classmethod
    def normalize_profile_pic(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized_value = value.strip()
        return normalized_value or None

    @model_validator(mode="after")
    def validate_at_least_one_field(self) -> "UserUpdate":
        if self.bio is None and self.interests is None and self.profile_pic is None:
            raise ValueError("At least one field must be provided for update")
        return self

    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    bio: str = ""
    interests: list[str] = Field(default_factory=list)
    profile_pic: str | None = Field(default=None, alias="profilePic")
    followers_count: int = Field(default=0, alias="followersCount", ge=0)
    following_count: int = Field(default=0, alias="followingCount", ge=0)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> EmailStr:
        return EmailStr(value.lower())

    @field_validator("password")
    @classmethod
    def normalize_password(cls, value: str) -> str:
        normalized_value = value.strip()
        if len(normalized_value) < 6:
            raise ValueError("Password must be at least 6 characters long")
        return normalized_value

    model_config = ConfigDict(extra="forbid")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    message: str
