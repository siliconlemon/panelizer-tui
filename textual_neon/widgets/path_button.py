from math import ceil

from textual.content import Content
from textual.events import Resize
from textual.reactive import reactive
from textual.timer import Timer
from typing_extensions import override

from textual_neon.widgets.neon_button import NeonButton, NEON_BUTTON_VARIANTS


class PathButton(NeonButton):
    """
    A button for displaying and interacting with file paths.
    Always stays one line tall, a path that does not fit scrolls sideways and wraps around.
    Inherits from NeonButton.
    """
    SCROLL_DISTANCE = 8
    """How many cells the path jumps by. It stands still in between, so that it can be read."""
    SCROLL_INTERVAL = 1.0
    """Seconds between two jumps."""
    SCROLL_HOLD = 1
    """How many extra intervals the path rests for each time it gets back to its start."""
    SCROLL_GAP = 8
    """How many spaces there are between the end of the path and its next start."""

    _scroll_x = reactive(0, init=False)

    DEFAULT_CSS = """
    PathButton {
        overflow-x: hidden;
        width: 1fr;
        height: 3;
        max-width: 100%;
        text-wrap: nowrap;
        color: $foreground;
        border: round $foreground;

        &:hover {
            text-style: underline;
            color: $foreground;
        }
        &.-active {
            color: $foreground 40%;
            border: round $accent 40%;
        }
        &:disabled {
            color: $foreground 40%;
            border: round $accent 40%;
        }
    }
    """

    def __init__(self, *args, **kwargs):
        self._scroll_step = 0
        self._scroll_timer: Timer | None = None
        super().__init__(*args, **kwargs)

    def on_mount(self) -> None:
        self._scroll_timer = self.set_interval(self.SCROLL_INTERVAL, self._scroll, pause=True)
        self._restart_scroll()

    def on_resize(self, _: Resize) -> None:
        self._restart_scroll()

    @override
    def watch_label(self, new_label: str) -> None:
        super().watch_label(new_label)
        self._restart_scroll()

    @property
    def _overflow(self) -> int:
        """How many cells of the path do not fit."""
        width = self.content_size.width
        return max(0, self.label.cell_length - width) if width else 0

    @property
    def _loop(self) -> str:
        """The path and the gap that follows it."""
        return self.label.plain.strip() + " " * self.SCROLL_GAP

    def _restart_scroll(self) -> None:
        """Goes back to the start of the path, and only keeps scrolling if there is something to scroll."""
        self._scroll_step = 0
        self._scroll_x = 0
        if self._scroll_timer is None:
            return
        if self._overflow and self.app.animation_level != "none":
            self._scroll_timer.resume()
        else:
            self._scroll_timer.pause()

    def _scroll(self) -> None:
        """Moves the path by one jump. The last one of each loop is shortened to end right at the start."""
        jumps = ceil(len(self._loop) / self.SCROLL_DISTANCE)
        self._scroll_step = (self._scroll_step + 1) % (self.SCROLL_HOLD + jumps)
        self._scroll_x = max(0, self._scroll_step - self.SCROLL_HOLD) * self.SCROLL_DISTANCE

    @override
    def render(self) -> Content:
        if not self._overflow:
            return self.label
        return Content((self._loop * 2)[self._scroll_x:self._scroll_x + self.content_size.width])

    @override
    def validate_variant(self, variant: str) -> str:
        if variant not in NEON_BUTTON_VARIANTS:
            raise ValueError(
                f"Valid PathButton variants are {list(NEON_BUTTON_VARIANTS)}. Current variant: {variant}"
            )
        return variant