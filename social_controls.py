"""MCP inputs for interacting with a visible web or device screen."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Point(Input):
    """Fractions of the current screen, from top left (0,0) to bottom right (1,1)."""
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)

    def pixels(self, size):
        return round(self.x * (size["width"] - 1)), round(self.y * (size["height"] - 1))


class Click(Input):
    kind: Literal["click"]
    name: str = Field(description="Exact accessible name, visible web text or native accessibility ID.")
    role: str | None = Field(default=None, description="Web accessibility role, such as button or textbox.")


class Tap(Input):
    kind: Literal["tap"]
    point: Point
    hold_ms: int = Field(default=0, ge=0, le=10000)


class Drag(Input):
    kind: Literal["drag"]
    start: Point
    end: Point
    duration_ms: int = Field(default=400, ge=50, le=10000)


class Scroll(Input):
    kind: Literal["scroll"]
    direction: Literal["up", "down"]


class TypeText(Input):
    kind: Literal["type"]
    text: str = Field(min_length=1, max_length=100000, description="Insert into the focused editable field.")


class Press(Input):
    kind: Literal["press"]
    key: Literal["Enter", "Tab", "Escape", "Backspace", "ArrowUp", "ArrowDown", "Space", "SelectAll"]


class Upload(Input):
    kind: Literal["upload"]
    files: list[str] = Field(min_length=1, max_length=20, description="Web upload from SOCIAL_MCP_MEDIA_DIR.")


class Back(Input):
    kind: Literal["back"]


class SaveDownload(Input):
    kind: Literal["save_download"]


Action = Annotated[Click | Tap | Drag | Scroll | TypeText | Press | Upload | Back | SaveDownload, Field(discriminator="kind")]
