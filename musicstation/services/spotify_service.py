"""Spotify service for authentication, search, and playback control."""

import spotipy
from spotipy.oauth2 import SpotifyOAuth
from musicstation.config import Config


class SpotifyService:
    """Handles all Spotify API interactions."""

    def __init__(self):
        self._sp = None
        self._auth_manager = None

    @property
    def is_configured(self):
        return bool(Config.SPOTIFY_CLIENT_ID and Config.SPOTIFY_CLIENT_SECRET)

    def get_auth_manager(self, cache_path=".spotify_cache"):
        """Get or create the SpotifyOAuth manager."""
        if self._auth_manager is None:
            self._auth_manager = SpotifyOAuth(
                client_id=Config.SPOTIFY_CLIENT_ID,
                client_secret=Config.SPOTIFY_CLIENT_SECRET,
                redirect_uri=Config.SPOTIFY_REDIRECT_URI,
                scope=Config.SPOTIFY_SCOPES,
                cache_path=cache_path,
                open_browser=False,
            )
        return self._auth_manager

    def get_auth_url(self):
        """Get the Spotify authorization URL."""
        return self.get_auth_manager().get_authorize_url()

    def handle_auth_callback(self, code):
        """Exchange auth code for access token."""
        auth_manager = self.get_auth_manager()
        auth_manager.get_access_token(code)
        self._sp = spotipy.Spotify(auth_manager=auth_manager)
        return True

    def get_client(self):
        """Get an authenticated Spotify client."""
        if self._sp is None:
            auth_manager = self.get_auth_manager()
            if auth_manager.get_cached_token():
                self._sp = spotipy.Spotify(auth_manager=auth_manager)
        return self._sp

    @property
    def is_authenticated(self):
        return self.get_client() is not None

    def search(self, query, search_type="track", limit=10):
        """Search Spotify for tracks, albums, or artists.

        Args:
            query: Search query string.
            search_type: One of 'track', 'album', 'artist'.
            limit: Max results to return.

        Returns:
            List of result dicts with normalized fields.
        """
        sp = self.get_client()
        if not sp:
            return []

        results = sp.search(q=query, type=search_type, limit=limit)
        key = f"{search_type}s"

        if search_type == "track":
            return [
                {
                    "id": t["id"],
                    "uri": t["uri"],
                    "name": t["name"],
                    "artist": ", ".join(a["name"] for a in t["artists"]),
                    "album": t["album"]["name"],
                    "duration_ms": t["duration_ms"],
                    "image": t["album"]["images"][0]["url"] if t["album"]["images"] else None,
                    "source": "spotify",
                }
                for t in results[key]["items"]
            ]
        elif search_type == "album":
            return [
                {
                    "id": a["id"],
                    "uri": a["uri"],
                    "name": a["name"],
                    "artist": ", ".join(ar["name"] for ar in a["artists"]),
                    "total_tracks": a["total_tracks"],
                    "image": a["images"][0]["url"] if a["images"] else None,
                    "source": "spotify",
                }
                for a in results[key]["items"]
            ]

        return results[key]["items"]

    def get_album_tracks(self, album_id):
        """Get all tracks in an album."""
        sp = self.get_client()
        if not sp:
            return []

        album = sp.album(album_id)
        return [
            {
                "id": t["id"],
                "uri": t["uri"],
                "name": t["name"],
                "artist": ", ".join(a["name"] for a in t["artists"]),
                "album": album["name"],
                "duration_ms": t["duration_ms"],
                "track_number": t["track_number"],
                "image": album["images"][0]["url"] if album["images"] else None,
                "source": "spotify",
            }
            for t in album["tracks"]["items"]
        ]

    def get_devices(self):
        """Get available Spotify Connect devices."""
        sp = self.get_client()
        if not sp:
            return []
        result = sp.devices()
        return result.get("devices", [])

    def play_track(self, uri, device_id=None):
        """Start playback of a track URI."""
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.start_playback(device_id=device_id, uris=[uri])
            return True
        except spotipy.SpotifyException as e:
            print(f"Spotify playback error: {e}")
            return False

    def play_album(self, uri, device_id=None):
        """Start playback of an album URI."""
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.start_playback(device_id=device_id, context_uri=uri)
            return True
        except spotipy.SpotifyException as e:
            print(f"Spotify playback error: {e}")
            return False

    def pause(self, device_id=None):
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.pause_playback(device_id=device_id)
            return True
        except spotipy.SpotifyException:
            return False

    def resume(self, device_id=None):
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.start_playback(device_id=device_id)
            return True
        except spotipy.SpotifyException:
            return False

    def next_track(self, device_id=None):
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.next_track(device_id=device_id)
            return True
        except spotipy.SpotifyException:
            return False

    def previous_track(self, device_id=None):
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.previous_track(device_id=device_id)
            return True
        except spotipy.SpotifyException:
            return False

    def set_volume(self, volume_percent, device_id=None):
        """Set volume (0-100)."""
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.volume(volume_percent, device_id=device_id)
            return True
        except spotipy.SpotifyException:
            return False

    def get_current_playback(self):
        """Get current playback state."""
        sp = self.get_client()
        if not sp:
            return None
        try:
            return sp.current_playback()
        except spotipy.SpotifyException:
            return None

    def seek(self, position_ms, device_id=None):
        """Seek to position in current track."""
        sp = self.get_client()
        if not sp:
            return False
        try:
            sp.seek_track(position_ms, device_id=device_id)
            return True
        except spotipy.SpotifyException:
            return False
