"""Shared window and navigation styling. Document colors belong to the reader."""
import json
from pathlib import Path

_tokens = json.loads(Path(__file__).with_name("graphite.json").read_text(encoding="utf8"))
CHROME = _tokens["chrome"]
SELECTED = _tokens["selected"]
HOVER = _tokens["hover"]
INK = _tokens["ink"]
MUTED = _tokens["muted"]
ACCENT = _tokens["accent"]
CAPTION_HEIGHT = _tokens["captionHeight"]
BUTTON_WIDTH = _tokens["windowButtonWidth"]
TAB_HEIGHT = _tokens["tabHeight"]
