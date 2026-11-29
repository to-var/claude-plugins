import json
import re
import unittest

from helpers import REPO

SKINS = REPO / "plugins" / "tmux-skins" / "tmux" / "skins"
PALETTES = REPO / "plugins" / "status-bar" / "hooks" / "palettes.ts"
BASE = ("000000", "800000", "008000", "808000", "000080", "800080", "008080", "c0c0c0",
        "808080", "ff0000", "00ff00", "ffff00", "0000ff", "ff00ff", "00ffff", "ffffff")


def to_hex(n):
    """The color of an xterm 256 number."""
    if n < 16:
        return "#" + BASE[n]
    if n < 232:
        steps = (0, 95, 135, 175, 215, 255)
        n -= 16
        return "#%02x%02x%02x" % (steps[n // 36], steps[n // 6 % 6], steps[n % 6])
    level = 8 + (n - 232) * 10
    return "#%02x%02x%02x" % (level, level, level)


class PaletteTest(unittest.TestCase):
    def test_the_bar_colors_match_the_tmux_skins(self):
        want = {}
        for path in sorted(SKINS.glob("*.json")):
            colors = json.loads(path.read_text(encoding="utf-8"))["colors"]
            want[path.stem] = (to_hex(colors["accent"]), to_hex(colors["accent2"]), to_hex(colors["dim"]))
        found = re.findall(r"^  '([a-z0-9-]+)': \{ fill: '(#\w+)', hot: '(#\w+)', dim: '(#\w+)' \},$",
                           PALETTES.read_text(encoding="utf-8"), re.M)
        self.assertEqual({name: (a, b, c) for name, a, b, c in found}, want)
