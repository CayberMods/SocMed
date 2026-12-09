import random

from rich.console import Group
from rich.panel import Panel
from rich.text import Text
from rich.align import Align
from rich import box

from modular.rich_ui import console

versi = "2.1"
author = "CayberMods"

PALETTE = [
    "#00E5FF",
    "#39FF14",
    "#FF00E5",
    "#FFD166",
    "#00FF9C",
    "#B388FF",
    "#FF5C8A",
    "#7AE7FF",
]

ART = r"""
 $$$$$$\                      $$\      $$\                 $$\
$$  __$$\                     $$$\    $$$ |                $$ |
$$ /  \__| $$$$$$\   $$$$$$$\ $$$$\  $$$$ | $$$$$$\   $$$$$$$ |
\$$$$$$\  $$  __$$\ $$  _____|$$\$$\$$ $$ |$$  __$$\ $$  __$$ |
 \____$$\ $$ /  $$ |$$ /      $$ \$$$  $$ |$$$$$$$$ |$$ /  $$ |
$$\   $$ |$$ |  $$ |$$ |      $$ |\$  /$$ |$$   ____|$$ |  $$ |
\$$$$$$  |\$$$$$$  |\$$$$$$$\ $$ | \_/ $$ |\$$$$$$$\ \$$$$$$$ |
 \______/  \______/  \_______|\__|     \__| \_______| \_______|
"""


def _hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(c))) for c in rgb)


def _mix(first, second, ratio):
    a = _hex_to_rgb(first)
    b = _hex_to_rgb(second)
    return _rgb_to_hex(tuple(a[i] + (b[i] - a[i]) * ratio for i in range(3)))


def _paint(line, start, end):
    text = Text()
    span = max(len(line) - 1, 1)
    for index, char in enumerate(line):
        text.append(char, style=_mix(start, end, index / span))
    return text


def get_banner():
    top, bottom = random.sample(PALETTE, 2)
    lines = ART.strip("\n").split("\n")
    art = Text()
    total = max(len(lines) - 1, 1)
    for index, line in enumerate(lines):
        ratio = index / total
        left = _mix(top, bottom, ratio)
        right = _mix(bottom, top, ratio)
        art.append_text(_paint(line, left, right))
        if index != len(lines) - 1:
            art.append("\n")

    version = Text()
    version.append(" SOCMED ", style=f"bold black on {top}")
    version.append(f" v{versi}", style=f"bold {bottom}")
    version.append("  •  ", style="muted")
    version.append(author, style="bold #B388FF")
    version.append("  •  ", style="muted")
    version.append("social media link discovery", style="muted")

    body = Group(art, Text(""), Align.center(version))

    return Panel(
        Align.center(body),
        border_style=f"bold {top}",
        box=box.ROUNDED,
        padding=(1, 2),
        title="[bold #B388FF]SOCMED[/bold #B388FF]",
        subtitle="[#7C8794]broken link hijacking toolkit[/#7C8794]",
    )


def print_banner():
    console.print(get_banner())
