"""Terminal UI for Music Station using Rich."""

import sys
import signal
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.prompt import Prompt
from rich.columns import Columns
from rich.live import Live

from musicstation.controller import MusicController, AudioSource
from musicstation.config import Config


console = Console()


class TerminalUI:
    """Interactive terminal interface for Music Station."""

    def __init__(self):
        self.controller = MusicController()
        self.running = True
        self.results = []
        self.spotify_device_id = None

        signal.signal(signal.SIGINT, self._handle_interrupt)

    def _handle_interrupt(self, sig, frame):
        self.controller.stop_all()
        console.print("\n[dim]Goodbye.[/dim]")
        sys.exit(0)

    def start(self):
        """Launch the TUI."""
        self._print_banner()
        self._setup_services()
        self._main_loop()

    def _print_banner(self):
        banner = Text()
        banner.append("  Music ", style="bold white")
        banner.append("Station", style="bold green")
        banner.append("  ", style="")

        subtitle = Text()
        subtitle.append("Spotify", style="green")
        subtitle.append(" + ", style="dim")
        subtitle.append("YouTube Music", style="red")
        subtitle.append(" Dual Controller", style="dim")

        panel = Panel(
            Text.from_markup(
                "[bold white]  Music [green]Station[/green][/bold white]\n"
                "[dim]  [green]Spotify[/green] + [red]YouTube Music[/red] Dual Controller[/dim]"
            ),
            border_style="blue",
            padding=(1, 2),
        )
        console.print(panel)

    def _setup_services(self):
        """Initialize connections to music services."""
        console.print()

        # Spotify
        if Config.SPOTIFY_CLIENT_ID:
            console.print("[green]Spotify:[/green] Checking authentication...")
            if self.controller.spotify.is_authenticated:
                console.print("[green]  Connected[/green]")
                devices = self.controller.spotify.get_devices()
                if devices:
                    console.print(f"[dim]  Found {len(devices)} device(s):[/dim]")
                    for d in devices:
                        active = " (active)" if d.get("is_active") else ""
                        console.print(f"[dim]    - {d['name']}{active}[/dim]")
                        if d.get("is_active"):
                            self.spotify_device_id = d["id"]
                else:
                    console.print("[yellow]  No active devices. Open Spotify on a device.[/yellow]")
            else:
                console.print("[yellow]  Not authenticated. Run the web UI first to auth,[/yellow]")
                console.print("[yellow]  or visit:[/yellow]")
                auth_url = self.controller.spotify.get_auth_url()
                console.print(f"[dim]  {auth_url}[/dim]")
        else:
            console.print("[yellow]Spotify:[/yellow] Not configured (set SPOTIFY_CLIENT_ID in .env)")

        # YouTube Music
        console.print("[red]YouTube Music:[/red] Initializing...")
        self.controller.ytmusic.ensure_client()
        console.print("[green]  Ready[/green] (unauthenticated search)")
        console.print()

    def _main_loop(self):
        """Main command loop."""
        self._print_help()
        console.print()

        while self.running:
            try:
                cmd = Prompt.ask("[bold blue]>[/bold blue]").strip()
            except (EOFError, KeyboardInterrupt):
                self._handle_interrupt(None, None)
                break

            if not cmd:
                continue

            parts = cmd.split(maxsplit=1)
            command = parts[0].lower()
            args = parts[1] if len(parts) > 1 else ""

            if command in ("q", "quit", "exit"):
                self.controller.stop_all()
                console.print("[dim]Goodbye.[/dim]")
                break
            elif command in ("s", "search"):
                self._do_search(args)
            elif command in ("sa", "search-album", "album"):
                self._do_search(args, search_type="album")
            elif command in ("p", "play"):
                self._do_play(args)
            elif command == "pause":
                self._do_pause()
            elif command == "resume":
                self._do_resume()
            elif command in ("n", "next"):
                self._do_next()
            elif command in ("b", "prev", "back"):
                self._do_prev()
            elif command == "stop":
                self._do_stop()
            elif command in ("src", "source"):
                self._do_set_source(args)
            elif command in ("v", "vol", "volume"):
                self._do_volume(args)
            elif command in ("d", "devices"):
                self._show_devices()
            elif command in ("sd", "set-device"):
                self._set_device(args)
            elif command in ("h", "help"):
                self._print_help()
            elif command == "status":
                self._show_status()
            else:
                # Treat as search query
                self._do_search(cmd)

    def _print_help(self):
        help_table = Table(show_header=False, box=None, padding=(0, 2))
        help_table.add_column("Command", style="cyan", min_width=22)
        help_table.add_column("Description", style="dim")

        commands = [
            ("s / search <query>", "Search for songs"),
            ("sa / album <query>", "Search for albums"),
            ("p / play <number>", "Play track # from results"),
            ("pause", "Pause playback"),
            ("resume", "Resume playback"),
            ("n / next", "Next track"),
            ("b / prev", "Previous track"),
            ("stop", "Stop all playback"),
            ("src <spotify|ytmusic>", "Set audio source"),
            ("v / volume <0-100>", "Set volume"),
            ("d / devices", "List Spotify devices"),
            ("sd / set-device <number>", "Select Spotify device"),
            ("status", "Show current status"),
            ("q / quit", "Exit"),
        ]
        for cmd, desc in commands:
            help_table.add_row(cmd, desc)

        console.print(Panel(help_table, title="Commands", border_style="dim"))

    def _do_search(self, query, search_type="track"):
        if not query:
            console.print("[yellow]Usage: search <query>[/yellow]")
            return

        console.print(f"[dim]Searching for '{query}'...[/dim]")

        results = self.controller.search_unified(query, search_type=search_type, limit=10)
        self.results = results
        self.controller.set_queue(results)

        if not results:
            console.print("[yellow]No results found.[/yellow]")
            return

        table = Table(title=f"Results for '{query}'", border_style="dim")
        table.add_column("#", style="dim", width=3, justify="right")
        table.add_column("Title", style="white", max_width=40)
        table.add_column("Artist", style="dim", max_width=25)
        table.add_column("Album", style="dim", max_width=20)
        table.add_column("SP", justify="center", width=3)
        table.add_column("YT", justify="center", width=3)

        for i, t in enumerate(results):
            sp_icon = "[green]Y[/green]" if t.get("spotify") else "[dim]-[/dim]"
            yt_icon = "[red]Y[/red]" if t.get("ytmusic") else "[dim]-[/dim]"
            table.add_row(
                str(i + 1),
                t.get("name", "?"),
                t.get("artist", "?"),
                t.get("album", ""),
                sp_icon,
                yt_icon,
            )

        console.print(table)
        console.print("[dim]Use 'play <number>' to play a track on both services.[/dim]")

    def _do_play(self, args):
        if not args:
            console.print("[yellow]Usage: play <number>[/yellow]")
            return

        try:
            idx = int(args) - 1
        except ValueError:
            console.print("[yellow]Please provide a track number.[/yellow]")
            return

        if idx < 0 or idx >= len(self.results):
            console.print(f"[yellow]Invalid track number. Choose 1-{len(self.results)}.[/yellow]")
            return

        track = self.results[idx]
        console.print(f"[bold]Playing:[/bold] {track['name']} - {track['artist']}")

        services = []
        if track.get("spotify"):
            services.append("[green]Spotify[/green]")
        if track.get("ytmusic"):
            services.append("[red]YouTube Music[/red]")
        console.print(f"  Services: {', '.join(services)}")

        audio = "[green]Spotify[/green]" if self.controller.audio_source == AudioSource.SPOTIFY else "[red]YouTube Music[/red]"
        console.print(f"  Audio from: {audio}")

        result = self.controller.play_from_queue(idx, spotify_device_id=self.spotify_device_id)
        if result:
            if result.get("spotify"):
                console.print("  [green]Spotify: playing[/green]")
            if result.get("ytmusic"):
                console.print("  [red]YT Music: playing[/red]")

    def _do_pause(self):
        self.controller.pause_all(spotify_device_id=self.spotify_device_id)
        console.print("[dim]Paused.[/dim]")

    def _do_resume(self):
        self.controller.resume_all(spotify_device_id=self.spotify_device_id)
        console.print("[dim]Resumed.[/dim]")

    def _do_next(self):
        result = self.controller.next_track(spotify_device_id=self.spotify_device_id)
        if result:
            track = self.results[self.controller._queue_index]
            console.print(f"[bold]Now playing:[/bold] {track['name']} - {track['artist']}")
        else:
            console.print("[yellow]No next track in queue.[/yellow]")

    def _do_prev(self):
        result = self.controller.previous_track(spotify_device_id=self.spotify_device_id)
        if result:
            track = self.results[self.controller._queue_index]
            console.print(f"[bold]Now playing:[/bold] {track['name']} - {track['artist']}")
        else:
            console.print("[yellow]No previous track.[/yellow]")

    def _do_stop(self):
        self.controller.stop_all(spotify_device_id=self.spotify_device_id)
        console.print("[dim]Stopped.[/dim]")

    def _do_set_source(self, source):
        source = source.strip().lower()
        if source in ("spotify", "sp"):
            self.controller.set_audio_source(AudioSource.SPOTIFY, spotify_device_id=self.spotify_device_id)
            console.print("[green]Audio source: Spotify[/green]")
        elif source in ("ytmusic", "yt", "youtube"):
            self.controller.set_audio_source(AudioSource.YTMUSIC, spotify_device_id=self.spotify_device_id)
            console.print("[red]Audio source: YouTube Music[/red]")
        else:
            console.print("[yellow]Usage: source <spotify|ytmusic>[/yellow]")

    def _do_volume(self, args):
        try:
            vol = int(args)
        except ValueError:
            console.print("[yellow]Usage: volume <0-100>[/yellow]")
            return

        vol = max(0, min(100, vol))

        if self.controller.audio_source == AudioSource.SPOTIFY:
            self.controller.spotify.set_volume(vol, device_id=self.spotify_device_id)
        else:
            self.controller.ytmusic.set_volume(vol)

        console.print(f"[dim]Volume: {vol}%[/dim]")

    def _show_devices(self):
        if not self.controller.spotify.is_authenticated:
            console.print("[yellow]Spotify not connected.[/yellow]")
            return

        devices = self.controller.spotify.get_devices()
        if not devices:
            console.print("[yellow]No Spotify devices found. Open Spotify somewhere.[/yellow]")
            return

        table = Table(title="Spotify Devices", border_style="dim")
        table.add_column("#", style="dim", width=3)
        table.add_column("Name", style="white")
        table.add_column("Type", style="dim")
        table.add_column("Active", justify="center")

        for i, d in enumerate(devices):
            active = "[green]Yes[/green]" if d.get("is_active") else "[dim]No[/dim]"
            selected = " *" if d["id"] == self.spotify_device_id else ""
            table.add_row(str(i + 1), d["name"] + selected, d.get("type", ""), active)

        console.print(table)

    def _set_device(self, args):
        devices = self.controller.spotify.get_devices()
        if not devices:
            console.print("[yellow]No devices found.[/yellow]")
            return

        try:
            idx = int(args) - 1
        except ValueError:
            console.print("[yellow]Usage: set-device <number>[/yellow]")
            return

        if 0 <= idx < len(devices):
            self.spotify_device_id = devices[idx]["id"]
            console.print(f"[green]Selected device: {devices[idx]['name']}[/green]")
        else:
            console.print("[yellow]Invalid device number.[/yellow]")

    def _show_status(self):
        info = Table(show_header=False, box=None, padding=(0, 2))
        info.add_column("Key", style="dim")
        info.add_column("Value")

        sp_status = "[green]Connected[/green]" if self.controller.spotify.is_authenticated else "[yellow]Not connected[/yellow]"
        info.add_row("Spotify", sp_status)
        info.add_row("YouTube Music", "[green]Ready[/green]" if self.controller.ytmusic.is_authenticated else "[dim]Unauthenticated[/dim]")

        source = "[green]Spotify[/green]" if self.controller.audio_source == AudioSource.SPOTIFY else "[red]YouTube Music[/red]"
        info.add_row("Audio Source", source)

        track = self.controller.current_track
        if track:
            sp = track.get("spotify")
            yt = track.get("ytmusic")
            name = (sp or yt or {}).get("name", "Unknown")
            artist = (sp or yt or {}).get("artist", "Unknown")
            info.add_row("Now Playing", f"{name} - {artist}")
        else:
            info.add_row("Now Playing", "[dim]Nothing[/dim]")

        console.print(Panel(info, title="Status", border_style="dim"))


def main():
    tui = TerminalUI()
    tui.start()
