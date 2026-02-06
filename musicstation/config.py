"""Configuration management for Music Station."""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
    SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "")
    SPOTIFY_REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "https://127.0.0.1:8888/callback/spotify")
    SPOTIFY_SCOPES = (
        "user-read-playback-state "
        "user-modify-playback-state "
        "user-read-currently-playing "
        "streaming "
        "user-library-read "
        "user-library-modify"
    )

    FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-me")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "8888"))

    @classmethod
    def validate(cls):
        """Check that required config values are set."""
        errors = []
        if not cls.SPOTIFY_CLIENT_ID:
            errors.append("SPOTIFY_CLIENT_ID is not set")
        if not cls.SPOTIFY_CLIENT_SECRET:
            errors.append("SPOTIFY_CLIENT_SECRET is not set")
        return errors
