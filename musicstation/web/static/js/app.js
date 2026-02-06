/**
 * Music Station - Dual Streaming Controller
 *
 * Manages simultaneous playback on Spotify (Web Playback SDK) and
 * YouTube Music (IFrame API) so both services register play credit.
 * User selects which service outputs audio; the other plays muted.
 */

// ============================================================
// State
// ============================================================
let audioSource = "spotify"; // "spotify" | "ytmusic"
let isPlaying = false;
let searchResults = [];
let currentIndex = -1;
let searchType = "track";
let searchTimeout = null;

// Players
let spotifyPlayer = null;
let spotifyDeviceId = null;
let spotifyReady = false;
let spotifyAccessToken = null;

let ytPlayer = null;
let ytReady = false;

// Progress tracking
let progressInterval = null;
let currentDurationMs = 0;
let currentPositionMs = 0;

// ============================================================
// Spotify Web Playback SDK
// ============================================================
window.onSpotifyWebPlaybackSDKReady = () => {
    if (!SPOTIFY_AUTHENTICATED) return;

    // Fetch a fresh token from our backend
    fetchSpotifyToken().then(token => {
        if (!token) return;
        spotifyAccessToken = token;
        initSpotifyPlayer(token);
    });
};

async function fetchSpotifyToken() {
    // The token is managed by spotipy on the server side.
    // We need an endpoint to get it for the Web Playback SDK.
    try {
        const resp = await fetch("/api/spotify-token");
        if (resp.ok) {
            const data = await resp.json();
            return data.token;
        }
    } catch (e) {
        console.log("Could not fetch Spotify token:", e);
    }
    return null;
}

function initSpotifyPlayer(token) {
    spotifyPlayer = new Spotify.Player({
        name: "Music Station",
        getOAuthToken: cb => { cb(token); },
        volume: audioSource === "spotify" ? 0.8 : 0,
    });

    spotifyPlayer.addListener("ready", ({ device_id }) => {
        console.log("Spotify Web Playback ready, device:", device_id);
        spotifyDeviceId = device_id;
        spotifyReady = true;
        updateBadge("spotifyBadge", true, "Spotify Ready");
    });

    spotifyPlayer.addListener("not_ready", () => {
        spotifyReady = false;
        updateBadge("spotifyBadge", false, "Spotify Disconnected");
    });

    spotifyPlayer.addListener("player_state_changed", state => {
        if (!state) return;
        isPlaying = !state.paused;
        updatePlayPauseButton();

        currentPositionMs = state.position;
        currentDurationMs = state.duration;
        updateProgress();
    });

    spotifyPlayer.addListener("initialization_error", ({ message }) => {
        console.error("Spotify init error:", message);
    });

    spotifyPlayer.addListener("authentication_error", ({ message }) => {
        console.error("Spotify auth error:", message);
    });

    spotifyPlayer.connect();
}

// ============================================================
// YouTube IFrame API
// ============================================================
function onYouTubeIframeAPIReady() {
    ytPlayer = new YT.Player("ytPlayer", {
        height: "1",
        width: "1",
        playerVars: {
            autoplay: 0,
            controls: 0,
            disablekb: 1,
            fs: 0,
            modestbranding: 1,
            rel: 0,
        },
        events: {
            onReady: onYTReady,
            onStateChange: onYTStateChange,
            onError: onYTError,
        },
    });
}

function onYTReady() {
    ytReady = true;
    // Set initial volume based on audio source
    if (audioSource === "ytmusic") {
        ytPlayer.setVolume(80);
    } else {
        ytPlayer.setVolume(0);
    }
    console.log("YouTube player ready");
}

function onYTStateChange(event) {
    // YT.PlayerState: ENDED=0, PLAYING=1, PAUSED=2, BUFFERING=3
    if (event.data === YT.PlayerState.ENDED) {
        playNext();
    }
}

function onYTError(event) {
    console.error("YouTube player error:", event.data);
}

// ============================================================
// Search
// ============================================================
const searchInput = document.getElementById("searchInput");

searchInput.addEventListener("input", () => {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => doSearch(), 400);
});

searchInput.addEventListener("keydown", e => {
    if (e.key === "Enter") {
        clearTimeout(searchTimeout);
        doSearch();
    }
});

// Search type toggle
document.querySelectorAll(".search-type-toggle button").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelector(".search-type-toggle .active").classList.remove("active");
        btn.classList.add("active");
        searchType = btn.dataset.type;
        if (searchInput.value.trim()) doSearch();
    });
});

async function doSearch() {
    const query = searchInput.value.trim();
    if (!query) return;

    const container = document.getElementById("resultsContainer");
    container.innerHTML = '<div class="loading"><div class="spinner"></div></div>';

    try {
        const resp = await fetch(`/api/search?q=${encodeURIComponent(query)}&type=${searchType}&limit=15`);
        const data = await resp.json();
        searchResults = data.results || [];
        renderResults();
    } catch (e) {
        container.innerHTML = '<div class="empty-state"><h3>Search failed</h3></div>';
    }
}

function renderResults() {
    const container = document.getElementById("resultsContainer");

    if (searchResults.length === 0) {
        container.innerHTML = '<div class="empty-state"><h3>No results found</h3></div>';
        return;
    }

    const header = `<div class="results-header">
        <h3>${searchResults.length} results</h3>
    </div>`;

    const tracks = searchResults.map((t, i) => {
        const hasSpotify = !!t.spotify;
        const hasYT = !!t.ytmusic;
        const duration = formatDuration(t.duration_ms || 0);
        const isCurrentTrack = i === currentIndex;

        return `<div class="track-item ${isCurrentTrack ? 'playing' : ''}"
                     onclick="playTrack(${i})"
                     title="Click to play on both services">
            <img class="art" src="${t.image || ''}" alt=""
                 onerror="this.style.background='var(--bg-tertiary)'">
            <div class="track-info">
                <div class="name">${escapeHtml(t.name)}</div>
                <div class="artist">${escapeHtml(t.artist)}${t.album ? ' &middot; ' + escapeHtml(t.album) : ''}</div>
            </div>
            <div class="track-sources">
                <span class="source-dot spotify ${hasSpotify ? 'available' : ''}"
                      title="Spotify: ${hasSpotify ? 'Available' : 'Not found'}"></span>
                <span class="source-dot ytmusic ${hasYT ? 'available' : ''}"
                      title="YT Music: ${hasYT ? 'Available' : 'Not found'}"></span>
            </div>
            <div class="track-duration">${duration}</div>
        </div>`;
    }).join("");

    container.innerHTML = header + `<div class="track-list">${tracks}</div>`;
}

// ============================================================
// Playback
// ============================================================
async function playTrack(index) {
    if (index < 0 || index >= searchResults.length) return;

    currentIndex = index;
    const track = searchResults[index];

    // Show player bar
    document.getElementById("playerBar").style.display = "grid";

    // Update player info
    document.getElementById("playerTrackName").textContent = track.name;
    document.getElementById("playerArtistName").textContent = track.artist;
    document.getElementById("playerArt").src = track.image || "";

    currentDurationMs = track.duration_ms || 0;
    currentPositionMs = 0;
    document.getElementById("timeTotal").textContent = formatDuration(currentDurationMs);
    document.getElementById("timeElapsed").textContent = "0:00";
    document.getElementById("progressFill").style.width = "0%";

    isPlaying = true;
    updatePlayPauseButton();
    renderResults(); // Update highlight

    // --- Play on Spotify ---
    if (track.spotify && spotifyReady && spotifyDeviceId) {
        const uri = track.spotify.uri || `spotify:track:${track.spotify.id}`;
        try {
            await fetch(`https://api.spotify.com/v1/me/player/play?device_id=${spotifyDeviceId}`, {
                method: "PUT",
                headers: {
                    "Authorization": `Bearer ${spotifyAccessToken}`,
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({ uris: [uri] }),
            });
        } catch (e) {
            console.error("Spotify play error:", e);
        }
    } else if (track.spotify) {
        // Fallback: server-side playback
        fetch("/api/play", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                spotify: track.spotify,
                spotify_server_playback: true,
                spotify_device_id: null,
            }),
        });
    }

    // --- Play on YouTube Music ---
    if (track.ytmusic && track.ytmusic.id && ytReady) {
        ytPlayer.loadVideoById({
            videoId: track.ytmusic.id,
            startSeconds: 0,
        });
    }

    // Apply current audio source volumes
    applyAudioSource();
    startProgressTracking();
}

function togglePlayPause() {
    if (isPlaying) {
        // Pause both
        if (spotifyPlayer) spotifyPlayer.pause();
        if (ytReady && ytPlayer.getPlayerState() === YT.PlayerState.PLAYING) {
            ytPlayer.pauseVideo();
        }
        isPlaying = false;
    } else {
        // Resume both
        if (spotifyPlayer) spotifyPlayer.resume();
        if (ytReady && ytPlayer.getPlayerState() === YT.PlayerState.PAUSED) {
            ytPlayer.playVideo();
        }
        isPlaying = true;
    }
    updatePlayPauseButton();
}

function playNext() {
    if (currentIndex + 1 < searchResults.length) {
        playTrack(currentIndex + 1);
    }
}

function playPrev() {
    if (currentIndex > 0) {
        playTrack(currentIndex - 1);
    }
}

// ============================================================
// Audio Source Switching
// ============================================================
function setAudioSource(source) {
    audioSource = source;

    document.getElementById("srcSpotify").classList.toggle("active", source === "spotify");
    document.getElementById("srcYtmusic").classList.toggle("active", source === "ytmusic");

    applyAudioSource();

    fetch("/api/playback/audio-source", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
    });
}

function applyAudioSource() {
    const volume = parseInt(document.getElementById("volumeSlider").value) / 100;

    if (audioSource === "spotify") {
        if (spotifyPlayer) spotifyPlayer.setVolume(volume);
        if (ytReady) ytPlayer.setVolume(0);
    } else {
        if (spotifyPlayer) spotifyPlayer.setVolume(0);
        if (ytReady) ytPlayer.setVolume(volume * 100);
    }
}

// Volume slider
document.getElementById("volumeSlider").addEventListener("input", () => {
    applyAudioSource();
});

// ============================================================
// Progress
// ============================================================
function startProgressTracking() {
    clearInterval(progressInterval);
    progressInterval = setInterval(updateProgressFromPlayers, 500);
}

function updateProgressFromPlayers() {
    if (!isPlaying) return;

    // Try Spotify first (more accurate)
    if (audioSource === "spotify" && spotifyPlayer) {
        spotifyPlayer.getCurrentState().then(state => {
            if (state) {
                currentPositionMs = state.position;
                currentDurationMs = state.duration;
                updateProgress();
            }
        });
    } else if (ytReady && ytPlayer.getCurrentTime) {
        currentPositionMs = ytPlayer.getCurrentTime() * 1000;
        if (ytPlayer.getDuration) {
            currentDurationMs = ytPlayer.getDuration() * 1000;
        }
        updateProgress();
    }
}

function updateProgress() {
    if (currentDurationMs <= 0) return;

    const pct = Math.min((currentPositionMs / currentDurationMs) * 100, 100);
    document.getElementById("progressFill").style.width = `${pct}%`;
    document.getElementById("timeElapsed").textContent = formatDuration(currentPositionMs);
    document.getElementById("timeTotal").textContent = formatDuration(currentDurationMs);
}

// Click on progress bar to seek
document.getElementById("progressTrack").addEventListener("click", e => {
    const rect = e.target.getBoundingClientRect();
    const pct = (e.clientX - rect.left) / rect.width;
    const seekMs = pct * currentDurationMs;

    if (spotifyPlayer) {
        spotifyPlayer.seek(seekMs);
    }
    if (ytReady) {
        ytPlayer.seekTo(seekMs / 1000, true);
    }
    currentPositionMs = seekMs;
    updateProgress();
});

// ============================================================
// Controls
// ============================================================
document.getElementById("btnPlayPause").addEventListener("click", togglePlayPause);
document.getElementById("btnNext").addEventListener("click", playNext);
document.getElementById("btnPrev").addEventListener("click", playPrev);

// Keyboard shortcuts
document.addEventListener("keydown", e => {
    if (e.target.tagName === "INPUT") return;

    switch (e.code) {
        case "Space":
            e.preventDefault();
            togglePlayPause();
            break;
        case "ArrowRight":
            if (e.shiftKey) playNext();
            break;
        case "ArrowLeft":
            if (e.shiftKey) playPrev();
            break;
    }
});

// ============================================================
// Helpers
// ============================================================
function updatePlayPauseButton() {
    document.getElementById("btnPlayPause").innerHTML = isPlaying ? "&#9646;&#9646;" : "&#9654;";
}

function updateBadge(id, connected, text) {
    const badge = document.getElementById(id);
    if (badge) {
        badge.className = `badge ${connected ? "connected" : "disconnected"}`;
        badge.querySelector(".dot").nextSibling.textContent = " " + text;
    }
}

function formatDuration(ms) {
    if (!ms || ms <= 0) return "0:00";
    const totalSec = Math.floor(ms / 1000);
    const min = Math.floor(totalSec / 60);
    const sec = totalSec % 60;
    return `${min}:${sec.toString().padStart(2, "0")}`;
}

function escapeHtml(str) {
    if (!str) return "";
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}
