#!/usr/bin/env python3
"""Music Station - Dual Music Streaming Controller

Launch with:
    python main.py web     - Start the web UI (recommended for dual playback credit)
    python main.py tui     - Start the terminal UI
    python main.py         - Default to web UI
"""

import sys
from musicstation.config import Config


def run_web():
    """Start the Flask web server."""
    from musicstation.web.app import create_app

    errors = Config.validate()
    if errors:
        print("Warning - configuration issues:")
        for e in errors:
            print(f"  - {e}")
        print("Some features may not work. See .env.example for setup.\n")

    app = create_app()
    print(f"\n  Music Station - Web UI")
    print(f"  Open https://127.0.0.1:{Config.FLASK_PORT} in your browser")
    print(f"  (Your browser will warn about the self-signed cert - that's expected, click through it)\n")
    app.run(
        host="0.0.0.0",
        port=Config.FLASK_PORT,
        debug=False,
        ssl_context="adhoc",
    )


def run_tui():
    """Start the terminal UI."""
    from musicstation.tui import main as tui_main

    errors = Config.validate()
    if errors:
        print("Warning - configuration issues:")
        for e in errors:
            print(f"  - {e}")
        print("Some features may not work. See .env.example for setup.\n")

    tui_main()


def main():
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "web"

    if mode in ("web", "server", "w"):
        run_web()
    elif mode in ("tui", "terminal", "cli", "t"):
        run_tui()
    elif mode in ("--help", "-h", "help"):
        print(__doc__)
    else:
        print(f"Unknown mode: {mode}")
        print("Usage: python main.py [web|tui]")
        sys.exit(1)


if __name__ == "__main__":
    main()
