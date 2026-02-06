"""Flask web application for Music Station."""

from flask import Flask, render_template, request, jsonify, redirect, session, url_for
from musicstation.config import Config
from musicstation.controller import MusicController

controller = MusicController()


def create_app():
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.secret_key = Config.FLASK_SECRET_KEY

    # --- Auth Routes ---

    @app.route("/")
    def index():
        spotify_authenticated = controller.spotify.is_authenticated
        return render_template(
            "index.html",
            spotify_authenticated=spotify_authenticated,
            spotify_client_id=Config.SPOTIFY_CLIENT_ID,
        )

    @app.route("/auth/spotify")
    def auth_spotify():
        """Redirect to Spotify auth."""
        auth_url = controller.spotify.get_auth_url()
        return redirect(auth_url)

    @app.route("/callback/spotify")
    def callback_spotify():
        """Handle Spotify OAuth callback."""
        code = request.args.get("code")
        if code:
            controller.spotify.handle_auth_callback(code)
        return redirect(url_for("index"))

    @app.route("/auth/ytmusic", methods=["POST"])
    def auth_ytmusic():
        """Initialize YouTube Music (uses OAuth or unauthenticated)."""
        oauth_path = request.json.get("oauth_path", "ytmusic_oauth.json")
        success = controller.ytmusic.authenticate_oauth(oauth_path)
        if not success:
            success = controller.ytmusic.authenticate_browser()
        return jsonify({"success": success})

    # --- Search Routes ---

    @app.route("/api/search")
    def api_search():
        """Search both services."""
        query = request.args.get("q", "")
        search_type = request.args.get("type", "track")
        limit = int(request.args.get("limit", "10"))

        if not query:
            return jsonify({"results": []})

        results = controller.search_unified(query, search_type=search_type, limit=limit)
        return jsonify({"results": results})

    @app.route("/api/search/spotify")
    def api_search_spotify():
        """Search Spotify only."""
        query = request.args.get("q", "")
        search_type = request.args.get("type", "track")
        limit = int(request.args.get("limit", "10"))

        if not query:
            return jsonify({"results": []})

        results = controller.spotify.search(query, search_type=search_type, limit=limit)
        return jsonify({"results": results})

    @app.route("/api/search/ytmusic")
    def api_search_ytmusic():
        """Search YouTube Music only."""
        query = request.args.get("q", "")
        search_type = request.args.get("type", "track")
        limit = int(request.args.get("limit", "10"))

        if not query:
            return jsonify({"results": []})

        results = controller.ytmusic.search(query, search_type=search_type, limit=limit)
        return jsonify({"results": results})

    # --- Album Routes ---

    @app.route("/api/album/spotify/<album_id>")
    def api_spotify_album(album_id):
        tracks = controller.spotify.get_album_tracks(album_id)
        return jsonify({"tracks": tracks})

    @app.route("/api/album/ytmusic/<browse_id>")
    def api_ytmusic_album(browse_id):
        tracks = controller.ytmusic.get_album_tracks(browse_id)
        return jsonify({"tracks": tracks})

    # --- Playback Control Routes ---

    @app.route("/api/play", methods=["POST"])
    def api_play():
        """Play a track on both services.

        For web mode, this returns the track IDs so the frontend
        can play them via embedded players (for credit).
        For Spotify server-side playback, it also triggers the API.
        """
        data = request.json
        spotify_track = data.get("spotify")
        ytmusic_track = data.get("ytmusic")
        device_id = data.get("spotify_device_id")

        # Store current track
        controller._current_track = {
            "spotify": spotify_track,
            "ytmusic": ytmusic_track,
        }

        result = {"spotify": False, "ytmusic": False}

        # Server-side Spotify playback (for when not using Web Playback SDK)
        if spotify_track and data.get("spotify_server_playback"):
            uri = spotify_track.get("uri", f"spotify:track:{spotify_track['id']}")
            result["spotify"] = controller.spotify.play_track(uri, device_id=device_id)

        # YT Music video ID for frontend embedded player
        if ytmusic_track:
            result["ytmusic"] = True
            result["ytmusic_video_id"] = ytmusic_track.get("id", "")

        if spotify_track:
            result["spotify_track_uri"] = spotify_track.get("uri", f"spotify:track:{spotify_track['id']}")
            result["spotify_track_id"] = spotify_track.get("id", "")

        return jsonify(result)

    @app.route("/api/playback/pause", methods=["POST"])
    def api_pause():
        device_id = request.json.get("spotify_device_id") if request.json else None
        controller.spotify.pause(device_id=device_id)
        return jsonify({"success": True})

    @app.route("/api/playback/resume", methods=["POST"])
    def api_resume():
        device_id = request.json.get("spotify_device_id") if request.json else None
        controller.spotify.resume(device_id=device_id)
        return jsonify({"success": True})

    @app.route("/api/playback/audio-source", methods=["POST"])
    def api_set_audio_source():
        """Set which service outputs audio (handled mostly client-side for web)."""
        source = request.json.get("source", "spotify")
        session["audio_source"] = source
        return jsonify({"source": source})

    @app.route("/api/devices/spotify")
    def api_spotify_devices():
        """List available Spotify Connect devices."""
        devices = controller.spotify.get_devices()
        return jsonify({"devices": devices})

    @app.route("/api/spotify-token")
    def api_spotify_token():
        """Provide the Spotify access token for the Web Playback SDK."""
        auth_manager = controller.spotify.get_auth_manager()
        token_info = auth_manager.get_cached_token()
        if token_info:
            # Refresh if needed
            if auth_manager.is_token_expired(token_info):
                token_info = auth_manager.refresh_access_token(token_info["refresh_token"])
            return jsonify({"token": token_info["access_token"]})
        return jsonify({"token": None}), 401

    @app.route("/api/status")
    def api_status():
        """Get current status of both services."""
        return jsonify({
            "spotify_authenticated": controller.spotify.is_authenticated,
            "spotify_configured": controller.spotify.is_configured,
            "ytmusic_authenticated": controller.ytmusic.is_authenticated,
            "current_track": controller.current_track,
            "audio_source": session.get("audio_source", "spotify"),
        })

    return app
