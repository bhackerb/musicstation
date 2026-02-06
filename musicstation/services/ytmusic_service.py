"""YouTube Music service for authentication, search, and playback control."""

import subprocess
import os
import signal
from ytmusicapi import YTMusic


class YTMusicService:
    """Handles all YouTube Music API interactions and local audio playback."""

    def __init__(self):
        self._ytm = None
        self._mpv_process = None
        self._current_video_id = None
        self._is_playing = False
        self._volume = 100

    def authenticate_oauth(self, oauth_path="ytmusic_oauth.json"):
        """Authenticate with YouTube Music using OAuth.

        Run `ytmusicapi oauth` in terminal first to generate the oauth file.
        """
        if os.path.exists(oauth_path):
            self._ytm = YTMusic(oauth_path)
            return True
        return False

    def authenticate_browser(self, headers_path=None):
        """Authenticate using browser cookies (no auth needed for search)."""
        try:
            if headers_path and os.path.exists(headers_path):
                self._ytm = YTMusic(headers_path)
            else:
                # Unauthenticated - search still works
                self._ytm = YTMusic()
            return True
        except Exception as e:
            print(f"YTMusic auth error: {e}")
            return False

    @property
    def is_authenticated(self):
        return self._ytm is not None

    def ensure_client(self):
        """Ensure we have at least an unauthenticated client for searching."""
        if self._ytm is None:
            self._ytm = YTMusic()

    def search(self, query, search_type="songs", limit=10):
        """Search YouTube Music for songs, albums, or artists.

        Args:
            query: Search query string.
            search_type: One of 'songs', 'albums', 'artists', 'videos'.
            limit: Max results to return.

        Returns:
            List of result dicts with normalized fields.
        """
        self.ensure_client()

        filter_map = {
            "track": "songs",
            "songs": "songs",
            "album": "albums",
            "albums": "albums",
            "artist": "artists",
            "artists": "artists",
            "video": "videos",
            "videos": "videos",
        }
        yt_filter = filter_map.get(search_type, "songs")

        try:
            results = self._ytm.search(query, filter=yt_filter, limit=limit)
        except Exception as e:
            print(f"YTMusic search error: {e}")
            return []

        if yt_filter == "songs":
            return [
                {
                    "id": r.get("videoId", ""),
                    "name": r.get("title", ""),
                    "artist": ", ".join(a["name"] for a in r.get("artists", []) if "name" in a),
                    "album": r.get("album", {}).get("name", "") if r.get("album") else "",
                    "duration": r.get("duration", ""),
                    "duration_seconds": r.get("duration_seconds", 0),
                    "image": r.get("thumbnails", [{}])[-1].get("url", "") if r.get("thumbnails") else "",
                    "source": "ytmusic",
                }
                for r in results
                if r.get("videoId")
            ]
        elif yt_filter == "albums":
            return [
                {
                    "id": r.get("browseId", ""),
                    "name": r.get("title", ""),
                    "artist": ", ".join(a["name"] for a in r.get("artists", []) if "name" in a),
                    "year": r.get("year", ""),
                    "image": r.get("thumbnails", [{}])[-1].get("url", "") if r.get("thumbnails") else "",
                    "source": "ytmusic",
                }
                for r in results
                if r.get("browseId")
            ]

        return results

    def get_album_tracks(self, browse_id):
        """Get all tracks in an album."""
        self.ensure_client()
        try:
            album = self._ytm.get_album(browse_id)
            return [
                {
                    "id": t.get("videoId", ""),
                    "name": t.get("title", ""),
                    "artist": ", ".join(a["name"] for a in t.get("artists", []) if "name" in a),
                    "album": album.get("title", ""),
                    "duration": t.get("duration", ""),
                    "duration_seconds": t.get("duration_seconds", 0),
                    "track_number": idx + 1,
                    "image": album.get("thumbnails", [{}])[-1].get("url", "") if album.get("thumbnails") else "",
                    "source": "ytmusic",
                }
                for idx, t in enumerate(album.get("tracks", []))
                if t.get("videoId")
            ]
        except Exception as e:
            print(f"YTMusic album error: {e}")
            return []

    def get_stream_url(self, video_id):
        """Extract audio stream URL using yt-dlp."""
        try:
            result = subprocess.run(
                [
                    "yt-dlp",
                    "-f", "bestaudio",
                    "--get-url",
                    "--no-warnings",
                    f"https://music.youtube.com/watch?v={video_id}",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            url = result.stdout.strip()
            return url if url else None
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            print(f"yt-dlp error: {e}")
            return None

    def play_track(self, video_id):
        """Play a YouTube Music track locally using mpv.

        This plays the actual audio through mpv for terminal mode.
        For web mode, the YouTube IFrame player is used instead.
        """
        self.stop()
        self._current_video_id = video_id

        url = f"https://music.youtube.com/watch?v={video_id}"
        try:
            self._mpv_process = subprocess.Popen(
                [
                    "mpv",
                    "--no-video",
                    f"--volume={self._volume}",
                    "--really-quiet",
                    "--input-ipc-server=/tmp/musicstation-mpv-socket",
                    url,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._is_playing = True
            return True
        except FileNotFoundError:
            print("mpv is not installed. Install it with: sudo apt install mpv")
            return False

    def stop(self):
        """Stop current mpv playback."""
        if self._mpv_process:
            try:
                self._mpv_process.send_signal(signal.SIGTERM)
                self._mpv_process.wait(timeout=3)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    self._mpv_process.kill()
                except ProcessLookupError:
                    pass
            self._mpv_process = None
        self._is_playing = False

    def pause(self):
        """Pause mpv playback via IPC."""
        if self._mpv_process and self._is_playing:
            self._send_mpv_command('{"command": ["set_property", "pause", true]}')
            self._is_playing = False
            return True
        return False

    def resume(self):
        """Resume mpv playback via IPC."""
        if self._mpv_process and not self._is_playing:
            self._send_mpv_command('{"command": ["set_property", "pause", false]}')
            self._is_playing = True
            return True
        return False

    def set_volume(self, volume_percent):
        """Set mpv volume (0-100)."""
        self._volume = max(0, min(100, volume_percent))
        if self._mpv_process:
            self._send_mpv_command(f'{{"command": ["set_property", "volume", {self._volume}]}}')
        return True

    def seek(self, seconds):
        """Seek to position in seconds."""
        if self._mpv_process:
            self._send_mpv_command(f'{{"command": ["seek", {seconds}, "absolute"]}}')
            return True
        return False

    def _send_mpv_command(self, command):
        """Send a JSON IPC command to mpv."""
        socket_path = "/tmp/musicstation-mpv-socket"
        try:
            import socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(socket_path)
            sock.send((command + "\n").encode())
            sock.close()
        except (ConnectionRefusedError, FileNotFoundError, OSError):
            pass

    @property
    def is_playing(self):
        if self._mpv_process and self._mpv_process.poll() is not None:
            self._is_playing = False
            self._mpv_process = None
        return self._is_playing

    @property
    def current_video_id(self):
        return self._current_video_id
