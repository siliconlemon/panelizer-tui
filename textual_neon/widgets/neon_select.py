from typing import Iterable, override

from rich.console import RenderableType
from textual.widgets import Select
# noinspection PyProtectedMember
from textual.widgets._select import SelectType


# TODO: Implement all of the css and classes, drop the inheritance
class NeonSelect(Select, inherit_css=True):
    """A skin for textual's native Select widget."""
    DEFAULT_CSS = """
    NeonSelect {
        min-height: 3;
        width: 1fr;
        border: none !important;
        
        SelectCurrent {
            color: $foreground;
            border: none !important;
            background: transparent;
            margin: 0;
            padding: 0 0 0 0 !important;
            height: 3;
            layers: outline arrow;
        }
        
        & > SelectOverlay {
            color: $foreground;
            padding: 0 1 0 1 !important;
        }
        
        OptionList {
            color: $foreground;
            background: transparent;
            padding: 0;
            &:focus-within, &:hover {
                border: round $foreground 70%;
            }
            & > .option-list--option-highlighted {
                color: $background;
                background: $accent;
                text-style: bold;
            }
            &:focus {
                background-tint: $foreground 5%;
                & > .option-list--option-highlighted {
                    color: $background;
                    background: $accent;
                    text-style: bold;
                }
            }
        }
        
        SelectCurrent > Static#label {
            color: $foreground;
            border: round $foreground 70%;
            background: transparent;
            layer: outline;
            padding-right: 3;
            &:hover {
                color: $foreground 70% !important; 
                border: round $accent;
            }
        }
        
        SelectCurrent.-has-value > Static#label {
            color: $foreground;
        }
        
        &:focus SelectCurrent > Static#label {
            color: $foreground;
            border: round $accent;
            text-style: $button-focus-text-style;
            &:hover {
                color: $foreground 70% !important; 
                border: round $accent 60%;
            }
        }
        
        &:focus SelectCurrent.-has-value > Static#label {
            color: $foreground;
        }
        
        /* Sits on top of the label, so that the outline runs around both */
        SelectCurrent > .arrow {
            layer: arrow;
            dock: right;
            margin: 1 2 0 0;
        }
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Forces compact layout for listed options
        if not self.compact:
            self.compact = True

    @override
    def set_options(self, options: Iterable[tuple[RenderableType, SelectType]]) -> None:
        options_formatted = map(
            lambda idx: (
                f" {idx[0].strip()} " if isinstance(idx[0], str) else idx[0], str(idx[1]),
            ),
            options,
        )
        super().set_options(options_formatted)