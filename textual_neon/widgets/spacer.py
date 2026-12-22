from textual.widget import Widget


class Spacer(Widget):
    """
    A fixed gap between two widgets. Takes up one blank line, or two cells inside a horizontal container,
    since a cell is about half as wide as it is tall.
    """
    DEFAULT_CSS = """
    Spacer {
        width: 100%;
        height: 1;

        &.-horizontal {
            width: 2;
        }
    }
    """

    def render(self) -> str:
        return ""

    def on_mount(self) -> None:
        self.set_class(self.parent.styles.layout.name == "horizontal", "-horizontal")
