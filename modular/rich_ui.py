import threading

from rich.console import Console
from rich.theme import Theme
from rich.text import Text
from rich.table import Table
from rich.progress import (
    Progress,
    SpinnerColumn,
    BarColumn,
    TextColumn,
    TimeElapsedColumn,
    MofNCompleteColumn,
)
from rich import box

ACCENT = "#00E5FF"
ACCENT2 = "#B388FF"
OK = "#00FF9C"
WARN = "#FFD166"
ERR = "#FF4D6D"
BROKEN = "#FF5C8A"
ACTIVE = "#3DFFA2"
LINK = "#7AE7FF"
MUTED = "#7C8794"

THEME = Theme(
    {
        "accent": f"bold {ACCENT}",
        "accent2": f"bold {ACCENT2}",
        "ok": f"bold {OK}",
        "warn": f"bold {WARN}",
        "err": f"bold {ERR}",
        "broken": f"bold {BROKEN}",
        "active": f"bold {ACTIVE}",
        "link": LINK,
        "muted": MUTED,
        "title": "bold bright_white",
    }
)

console = Console(theme=THEME, highlight=False)

_lock = threading.Lock()

LEVELS = {
    "INF": ("INFO", f"bold black on {ACCENT}"),
    "OK": (" OK ", f"bold black on {OK}"),
    "WRN": ("WARN", f"bold black on {WARN}"),
    "ERR": ("FAIL", f"bold white on {ERR}"),
    "DBG": (" DBG", "bold grey70 on #2A2F36"),
}

PLATFORM_STYLES = {
    "instagram": "bold #FF4D9D",
    "telegram": "bold #29B6F6",
    "youtube": "bold #FF3D3D",
    "tiktok": "bold #25F4EE",
    "twitter": "bold #7AE7FF",
    "facebook": "bold #4D8BFF",
    "linkedin": "bold #3D9BE9",
    "github": "bold #E6E6E6",
    "reddit": "bold #FF6A3D",
    "discord": "bold #8C9EFF",
    "spotify": "bold #1ED760",
    "medium": "bold #B8B8B8",
    "twitch": "bold #B388FF",
    "threads": "bold #E6E6E6",
    "pinterest": "bold #FF4D4D",
    "snapchat": "bold #FFE94D",
    "onlyfans": "bold #4DA6FF",
}


def _print(*args, **kwargs):
    with _lock:
        console.print(*args, **kwargs)


def platform_style(platform):
    return PLATFORM_STYLES.get(str(platform).lower(), "bold #3DFFA2")


def emit(level, message, detail=None):
    badge, badge_style = LEVELS.get(str(level).upper(), LEVELS["INF"])
    line = Text()
    line.append(f" {badge} ", style=badge_style)
    line.append(" ")
    line.append(str(message), style="title")
    if detail:
        line.append("  ")
        line.append(str(detail), style="muted")
    _print(line, soft_wrap=True)


def detail(label, value):
    line = Text()
    line.append(f"       {label} ", style="muted")
    line.append(str(value), style="bright_white")
    _print(line, soft_wrap=True)


def section(title, subtitle=None):
    _print()
    head = Text()
    head.append("❯ ", style="accent")
    head.append(title.upper(), style="accent2")
    if subtitle:
        head.append("  ")
        head.append(subtitle, style="muted")
    _print(head)
    _print(Text("─" * max(len(title) + 6, 24), style="muted"), soft_wrap=True)


def status_line(code, domain, server=None, response_time=None, extra=None):
    if code == 200:
        style = "ok"
    elif isinstance(code, int) and 300 <= code < 400:
        style = "warn"
    else:
        style = "err"
    line = Text()
    line.append("  ❯ ", style="muted")
    line.append(f"{code}", style=style)
    line.append("  ")
    line.append(str(domain), style="link")
    if server:
        line.append(f"  {server}", style="muted")
    if response_time is not None:
        line.append(f"  {response_time:.2f}s", style="muted")
    if extra:
        line.append(f"  {extra}", style="muted")
    _print(line, soft_wrap=True)


def platform_line(platform, link):
    line = Text()
    line.append("      └ ", style="muted")
    line.append(f"{str(platform).upper()}", style=platform_style(platform))
    line.append("  ")
    line.append(str(link), style="link")
    _print(line, soft_wrap=True)


def link_status_line(state, platform, url, source=None, detail_text=None):
    state_style = {"BROKEN": "broken", "ACTIVE": "active"}.get(state, "warn")
    line = Text()
    line.append("  ● ", style=state_style)
    line.append(f"{state} ", style=state_style)
    line.append(f"{str(platform).upper()}", style=platform_style(platform))
    line.append("  ")
    line.append(str(url), style="link")
    if source:
        line.append(f"  → {source}", style="muted")
    if detail_text:
        line.append(f"  ({detail_text})", style="muted")
    _print(line, soft_wrap=True)


def make_progress(description="Scanning"):
    return Progress(
        SpinnerColumn(style="bold #B388FF"),
        TextColumn("[bold #00E5FF]{task.description}[/]"),
        BarColumn(
            bar_width=None,
            complete_style=ACCENT,
            finished_style=OK,
            pulse_style=ACCENT2,
        ),
        MofNCompleteColumn(),
        TextColumn(f"[{MUTED}]•[/]"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    )


def stats_table(stats):
    total = sum(stats.values()) or 1
    table = Table(
        box=box.ROUNDED,
        border_style=ACCENT2,
        header_style="bold #00E5FF",
        expand=False,
        pad_edge=False,
    )
    table.add_column("Platform", no_wrap=True)
    table.add_column("Links", justify="right", style=OK)
    table.add_column("Share", justify="right", style=MUTED)
    for platform, count in sorted(stats.items(), key=lambda item: item[1], reverse=True):
        table.add_row(
            Text(str(platform).upper(), style=platform_style(platform)),
            str(count),
            f"{count / total * 100:.0f}%",
        )
    return table


def results_table(results):
    table = Table(
        box=box.SIMPLE_HEAVY,
        border_style=ACCENT2,
        header_style="bold #00E5FF",
        show_lines=False,
        pad_edge=False,
        expand=False,
    )
    table.add_column("Status", no_wrap=True)
    table.add_column("Platform", no_wrap=True)
    table.add_column("Link", overflow="fold")
    table.add_column("Source", overflow="fold", style=MUTED)
    table.add_column("HTTP", justify="center", style=MUTED)
    for result in results:
        broken = bool(result.get("broken"))
        state = "BROKEN" if broken else "ACTIVE"
        table.add_row(
            Text(state, style="broken" if broken else "active"),
            Text(str(result.get("platform", "")).upper(), style=platform_style(result.get("platform", ""))),
            Text(str(result.get("link", "")), style="link"),
            str(result.get("website", "")),
            str(result.get("status", "")),
        )
    return table


def history_table(rows):
    table = Table(
        box=box.ROUNDED,
        border_style=ACCENT2,
        header_style="bold #00E5FF",
        pad_edge=False,
        expand=False,
    )
    table.add_column("Timestamp", style=MUTED, no_wrap=True)
    table.add_column("Domain", style="link")
    table.add_column("Platform", no_wrap=True)
    table.add_column("Link", overflow="fold", style="link")
    table.add_column("HTTP", justify="center", style=OK)
    for row in rows:
        platform = row[2]
        table.add_row(
            str(row[0]),
            str(row[1]),
            Text(str(platform).upper(), style=platform_style(platform)),
            str(row[3]),
            str(row[4]),
        )
    return table


def print_table(table):
    _print(table)
