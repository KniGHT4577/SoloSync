from functools import lru_cache
import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.PROJECT_NAME = self._get_env("PROJECT_NAME")
        self.VERSION = self._get_env("VERSION")
        self.API_V1_PREFIX = self._get_env("API_V1_PREFIX")
        self.MONGO_URI = self._get_env("MONGO_URI")
        self.SECRET_KEY = self._get_env("SECRET_KEY")
        self.ALGORITHM = self._get_env("ALGORITHM")
        self.ACCESS_TOKEN_EXPIRE_MINUTES = self._get_int_env("ACCESS_TOKEN_EXPIRE_MINUTES")
        self.BCRYPT_ROUNDS = self._get_int_env("BCRYPT_ROUNDS")
        self.HOST = self._get_optional_env("HOST", "0.0.0.0")
        self.PORT = self._get_optional_int_env("PORT", 10000)

    def _get_env(self, key: str) -> str:
        value = os.getenv(key)
        if value is None or not value.strip():
            raise ValueError(f"Missing required environment variable: {key}")
        return value.strip()

    def _get_optional_env(self, key: str, default: str) -> str:
        value = os.getenv(key)
        if value is None or not value.strip():
            return default
        return value.strip()

    def _get_int_env(self, key: str) -> int:
        value = self._get_env(key)
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f"Environment variable {key} must be an integer") from exc

    def _get_optional_int_env(self, key: str, default: int) -> int:
        value = os.getenv(key)
        if value is None or not value.strip():
            return default
        try:
            return int(value.strip())
        except ValueError as exc:
            raise ValueError(f"Environment variable {key} must be an integer") from exc


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
