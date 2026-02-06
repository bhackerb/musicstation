# Music Station

Dual music streaming controller that plays tracks on both **Spotify** and **YouTube Music** simultaneously. You get play credit on both services while choosing which one outputs audio.

## How It Works

When you play a track, Music Station:
1. Searches both Spotify and YouTube Music for the same song
2. Plays the track on **both** services at the same time
3. You choose which service outputs the audio you hear
4. The other service plays silently, still registering the stream/play

### Web UI (Recommended)
- Uses **Spotify Web Playback SDK** - creates a real Spotify player in your browser
- Uses **YouTube IFrame Player API** - embeds the real YouTube player
- Both players run simultaneously; toggle which one you hear
- Plays count on both services because both use official player SDKs

### Terminal UI
- Controls Spotify via the **Spotify Web API** (plays on your active Spotify device)
- Plays YouTube Music via **mpv** (using yt-dlp for stream extraction)
- Both play simultaneously with volume-based audio source switching

## Requirements

- Python 3.10+
- **Spotify Premium** account (required for playback control)
- A Spotify Developer App ([create one here](https://developer.spotify.com/dashboard))
- For terminal mode: `mpv` and `yt-dlp` installed
- YouTube Music works without authentication (search is public)

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

For terminal mode, also install:
```bash
# macOS
brew install mpv yt-dlp

# Ubuntu/Debian
sudo apt install mpv
pip install yt-dlp
```

### 2. Configure Spotify

1. Go to [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
2. Create a new app
3. Set the Redirect URI to `https://127.0.0.1:8888/callback/spotify`
4. Copy your Client ID and Client Secret

```bash
cp .env.example .env
# Edit .env with your Spotify credentials
```

### 3. (Optional) YouTube Music Authentication

YouTube Music search works without auth. For access to your library/playlists:

```bash
ytmusicapi oauth
# Follow the prompts - creates ytmusic_oauth.json
```

## Usage

### Web UI (recommended for dual playback credit)

```bash
python main.py web
# Open https://127.0.0.1:8888 (accept the self-signed cert warning)
```

1. Connect your Spotify account (click the auth button)
2. Search for any song or album
3. Click a result to play on both services
4. Use the **audio source toggle** to switch which service you hear
5. Both services are always playing (the muted one still counts plays)

### Terminal UI

```bash
python main.py tui
```

Commands:
| Command | Description |
|---|---|
| `search <query>` | Search for songs |
| `album <query>` | Search for albums |
| `play <number>` | Play track from results on both services |
| `pause` / `resume` | Pause/resume both |
| `next` / `prev` | Next/previous track |
| `source spotify` | Listen via Spotify |
| `source ytmusic` | Listen via YouTube Music |
| `volume <0-100>` | Set volume |
| `devices` | List Spotify devices |
| `status` | Show current state |

## Architecture

```
musicstation/
  config.py              # Environment/config management
  controller.py          # Dual playback orchestration
  tui.py                 # Terminal interface (Rich)
  services/
    spotify_service.py   # Spotify API (spotipy)
    ytmusic_service.py   # YouTube Music API (ytmusicapi) + mpv playback
  web/
    app.py               # Flask backend
    templates/
      index.html         # Web UI with embedded players
    static/
      css/style.css      # Dark theme UI
      js/app.js          # Spotify Web Playback SDK + YouTube IFrame API
main.py                  # Entry point
```

## Audio Source Switching

The key feature: both services **always** play the same track. You toggle which one you hear:

- **Web UI**: Volume is toggled between the two embedded players. The muted player still runs and registers plays.
- **Terminal UI**: Spotify volume is controlled via API; mpv volume is controlled locally. The muted service still plays.

This means every track you listen to counts as a play on **both** Spotify and YouTube Music.
