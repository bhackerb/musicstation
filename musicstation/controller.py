"""Unified music controller that coordinates dual playback across Spotify and YouTube Music."""

from musicstation.services.spotify_service import SpotifyService
from musicstation.services.ytmusic_service import YTMusicService


class AudioSource:
    SPOTIFY = "spotify"
    YTMUSIC = "ytmusic"


class MusicController:
    """Orchestrates dual playback: both services play the same music,
    user chooses which one outputs audio."""

    def __init__(self):
        self.spotify = SpotifyService()
        self.ytmusic = YTMusicService()
        self.audio_source = AudioSource.SPOTIFY
        self._current_track = None
        self._queue = []
        self._queue_index = -1

    @property
    def current_track(self):
        return self._current_track

    def search(self, query, search_type="track", limit=10):
        """Search both services and return combined results.

        Returns a dict with 'spotify' and 'ytmusic' results.
        """
        spotify_type = search_type
        ytmusic_type = search_type

        spotify_results = []
        ytmusic_results = []

        if self.spotify.is_authenticated:
            spotify_results = self.spotify.search(query, search_type=spotify_type, limit=limit)

        ytmusic_results = self.ytmusic.search(query, search_type=ytmusic_type, limit=limit)

        return {
            "spotify": spotify_results,
            "ytmusic": ytmusic_results,
        }

    def search_unified(self, query, search_type="track", limit=10):
        """Search both services and return matched/unified results.

        Attempts to pair Spotify and YT Music results for the same track.
        """
        results = self.search(query, search_type=search_type, limit=limit)

        unified = []
        used_yt = set()

        for sp_track in results["spotify"]:
            best_match = None
            best_score = 0

            for i, yt_track in enumerate(results["ytmusic"]):
                if i in used_yt:
                    continue
                score = self._match_score(sp_track, yt_track)
                if score > best_score:
                    best_score = score
                    best_match = (i, yt_track)

            yt_matched = None
            if best_match and best_score >= 2:
                used_yt.add(best_match[0])
                yt_matched = best_match[1]

            unified.append({
                "name": sp_track["name"],
                "artist": sp_track["artist"],
                "album": sp_track.get("album", ""),
                "image": sp_track.get("image", ""),
                "duration_ms": sp_track.get("duration_ms", 0),
                "spotify": sp_track,
                "ytmusic": yt_matched,
            })

        # Add unmatched YT results
        for i, yt_track in enumerate(results["ytmusic"]):
            if i not in used_yt:
                unified.append({
                    "name": yt_track["name"],
                    "artist": yt_track["artist"],
                    "album": yt_track.get("album", ""),
                    "image": yt_track.get("image", ""),
                    "duration_ms": yt_track.get("duration_seconds", 0) * 1000,
                    "spotify": None,
                    "ytmusic": yt_track,
                })

        return unified

    def play_on_both(self, spotify_track=None, ytmusic_track=None, spotify_device_id=None):
        """Play a track on both services simultaneously.

        Both services play the music. The 'audio_source' setting determines
        which one the user actually hears. The other plays silently (muted)
        to register the play/stream credit.

        For web mode: both embedded players play, one is muted.
        For terminal mode: Spotify plays on its device, YT Music plays via mpv.
        """
        results = {"spotify": False, "ytmusic": False}

        self._current_track = {
            "spotify": spotify_track,
            "ytmusic": ytmusic_track,
        }

        # Start Spotify playback
        if spotify_track and self.spotify.is_authenticated:
            uri = spotify_track.get("uri", f"spotify:track:{spotify_track['id']}")
            results["spotify"] = self.spotify.play_track(uri, device_id=spotify_device_id)

            # Mute Spotify if YT Music is the audio source
            if self.audio_source == AudioSource.YTMUSIC:
                self.spotify.set_volume(0, device_id=spotify_device_id)
            else:
                self.spotify.set_volume(100, device_id=spotify_device_id)

        # Start YouTube Music playback
        if ytmusic_track:
            video_id = ytmusic_track.get("id", "")
            if video_id:
                results["ytmusic"] = self.ytmusic.play_track(video_id)

                # Mute mpv if Spotify is the audio source
                if self.audio_source == AudioSource.SPOTIFY:
                    self.ytmusic.set_volume(0)
                else:
                    self.ytmusic.set_volume(100)

        return results

    def set_audio_source(self, source, spotify_device_id=None):
        """Switch which service outputs audio.

        The other service continues playing silently for credit.
        """
        self.audio_source = source

        if source == AudioSource.SPOTIFY:
            self.spotify.set_volume(100, device_id=spotify_device_id)
            self.ytmusic.set_volume(0)
        else:
            self.spotify.set_volume(0, device_id=spotify_device_id)
            self.ytmusic.set_volume(100)

    def pause_all(self, spotify_device_id=None):
        """Pause both services."""
        self.spotify.pause(device_id=spotify_device_id)
        self.ytmusic.pause()

    def resume_all(self, spotify_device_id=None):
        """Resume both services."""
        self.spotify.resume(device_id=spotify_device_id)
        self.ytmusic.resume()

    def stop_all(self, spotify_device_id=None):
        """Stop both services."""
        self.spotify.pause(device_id=spotify_device_id)
        self.ytmusic.stop()

    def set_queue(self, tracks):
        """Set the play queue from unified search results."""
        self._queue = tracks
        self._queue_index = -1

    def play_from_queue(self, index, spotify_device_id=None):
        """Play a specific track from the queue."""
        if 0 <= index < len(self._queue):
            self._queue_index = index
            track = self._queue[index]
            return self.play_on_both(
                spotify_track=track.get("spotify"),
                ytmusic_track=track.get("ytmusic"),
                spotify_device_id=spotify_device_id,
            )
        return {"spotify": False, "ytmusic": False}

    def next_track(self, spotify_device_id=None):
        """Play next track in queue."""
        if self._queue_index + 1 < len(self._queue):
            return self.play_from_queue(self._queue_index + 1, spotify_device_id)
        return None

    def previous_track(self, spotify_device_id=None):
        """Play previous track in queue."""
        if self._queue_index - 1 >= 0:
            return self.play_from_queue(self._queue_index - 1, spotify_device_id)
        return None

    @staticmethod
    def _match_score(sp_track, yt_track):
        """Score how well a Spotify track matches a YT Music track."""
        score = 0
        sp_name = sp_track.get("name", "").lower().strip()
        yt_name = yt_track.get("name", "").lower().strip()
        sp_artist = sp_track.get("artist", "").lower().strip()
        yt_artist = yt_track.get("artist", "").lower().strip()

        # Name matching
        if sp_name == yt_name:
            score += 3
        elif sp_name in yt_name or yt_name in sp_name:
            score += 2

        # Artist matching
        sp_artists = set(a.strip() for a in sp_artist.split(","))
        yt_artists = set(a.strip() for a in yt_artist.split(","))
        if sp_artists & yt_artists:
            score += 2
        elif sp_artist in yt_artist or yt_artist in sp_artist:
            score += 1

        return score
