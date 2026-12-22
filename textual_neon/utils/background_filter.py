from functools import lru_cache

from rich.segment import Segment
from rich.style import Style
from textual.color import Color
from textual.filter import LineFilter

TERMINAL_BACKGROUND = Style(bgcolor="default")


class BackgroundFilter(LineFilter):
    """Swaps one background color for the terminal's own, and leaves everything else as it is."""

    def __init__(self, background: Color) -> None:
        super().__init__()
        self._triplet = background.rich_color.triplet

    @lru_cache(1024)
    def _swap(self, style: Style) -> Style:
        if style.bgcolor is None or style.bgcolor.triplet != self._triplet:
            return style
        return style + TERMINAL_BACKGROUND

    def apply(self, segments: list[Segment], background: Color) -> list[Segment]:
        return [
            Segment(text, None if style is None else self._swap(style))
            for text, style, _ in segments
        ]
