"""Home-screen customization model (original implementation).

Sections/widgets ordering and visibility, pinned tools, theme colours
with WCAG contrast validation, layout density/columns, greeting and
background choice.  Unknown ids from a newer/older build are dropped
with a report instead of crashing; v1 settings migrate to v2.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

KNOWN_SECTIONS = ["greeting", "quick_actions", "recent_projects",
                  "templates", "tools", "assets", "downloads",
                  "community", "tips"]
KNOWN_WIDGETS = ["storage", "render_queue", "streak", "clock",
                 "featured_template", "changelog"]
DEFAULT_PINNED_TOOLS = ["new_project", "import", "templates",
                        "downloader", "assets"]
_HEX = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")


def parse_hex(color: str) -> tuple[float, float, float]:
    if not _HEX.match(color):
        raise ValueError(f"invalid hex colour {color!r}")
    h = color[1:7]
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore


def _luminance(rgb: tuple[float, float, float]) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = _luminance(parse_hex(fg)), _luminance(parse_hex(bg))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


@dataclass
class HomeTheme:
    background: str = "#101014"
    surface: str = "#1b1b22"
    text: str = "#f2f2f5"
    muted_text: str = "#a7a7b3"
    accent: str = "#7c5cff"
    on_accent: str = "#ffffff"
    corner_radius: float = 16.0

    def validate(self) -> list[str]:
        problems = []
        for name in ("background", "surface", "text", "muted_text",
                     "accent", "on_accent"):
            try:
                parse_hex(getattr(self, name))
            except ValueError:
                problems.append(f"theme.{name} is not a hex colour")
        if problems:
            return problems
        if contrast_ratio(self.text, self.background) < 4.5:
            problems.append("text/background contrast below WCAG AA 4.5")
        if contrast_ratio(self.muted_text, self.background) < 3.0:
            problems.append("muted_text/background contrast below 3.0")
        if contrast_ratio(self.on_accent, self.accent) < 3.0:
            problems.append("on_accent/accent contrast below 3.0")
        if not 0 <= self.corner_radius <= 40:
            problems.append("corner_radius out of range 0..40")
        return problems


@dataclass
class HomeConfig:
    version: int = 2
    section_order: list[str] = field(
        default_factory=lambda: list(KNOWN_SECTIONS))
    hidden_sections: list[str] = field(default_factory=list)
    widgets: list[str] = field(default_factory=list)
    pinned_tools: list[str] = field(
        default_factory=lambda: list(DEFAULT_PINNED_TOOLS))
    theme: HomeTheme = field(default_factory=HomeTheme)
    columns: int = 2                 # project grid columns (1..4)
    density: str = "comfortable"     # comfortable|compact
    greeting_name: str = ""
    show_greeting: bool = True
    background_image: str | None = None
    background_dim: float = 0.4      # 0..1 overlay opacity
    recent_limit: int = 12

    # -- editing ---------------------------------------------------------
    def move_section(self, section: str, to_index: int) -> None:
        if section not in self.section_order:
            raise KeyError(section)
        self.section_order.remove(section)
        to_index = max(0, min(to_index, len(self.section_order)))
        self.section_order.insert(to_index, section)

    def set_section_visible(self, section: str, visible: bool) -> None:
        if section not in KNOWN_SECTIONS:
            raise KeyError(section)
        if visible and section in self.hidden_sections:
            self.hidden_sections.remove(section)
        if not visible and section not in self.hidden_sections:
            self.hidden_sections.append(section)

    def visible_sections(self) -> list[str]:
        return [s for s in self.section_order
                if s not in self.hidden_sections]

    def pin_tool(self, tool: str, index: int | None = None) -> None:
        if tool in self.pinned_tools:
            self.pinned_tools.remove(tool)
        if index is None:
            self.pinned_tools.append(tool)
        else:
            self.pinned_tools.insert(
                max(0, min(index, len(self.pinned_tools))), tool)

    def unpin_tool(self, tool: str) -> None:
        if tool in self.pinned_tools:
            self.pinned_tools.remove(tool)

    def toggle_widget(self, widget: str) -> bool:
        if widget not in KNOWN_WIDGETS:
            raise KeyError(widget)
        if widget in self.widgets:
            self.widgets.remove(widget)
            return False
        self.widgets.append(widget)
        return True

    # -- validation / persistence -----------------------------------------
    def validate(self) -> list[str]:
        problems = list(self.theme.validate())
        if not 1 <= self.columns <= 4:
            problems.append("columns out of range 1..4")
        if self.density not in ("comfortable", "compact"):
            problems.append(f"unknown density {self.density!r}")
        if not 0.0 <= self.background_dim <= 1.0:
            problems.append("background_dim out of range 0..1")
        if not 1 <= self.recent_limit <= 100:
            problems.append("recent_limit out of range 1..100")
        if len(self.pinned_tools) != len(set(self.pinned_tools)):
            problems.append("duplicate pinned tools")
        return problems

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> tuple["HomeConfig", list[str]]:
        """Load + sanitise; returns (config, notes about dropped data)."""
        notes: list[str] = []
        if data.get("version", 1) == 1:
            data = _migrate_v1(data)
            notes.append("migrated home config v1 -> v2")
        cfg = cls()
        order = [s for s in data.get("section_order", KNOWN_SECTIONS)]
        unknown = [s for s in order if s not in KNOWN_SECTIONS]
        if unknown:
            notes.append(f"dropped unknown sections: {unknown}")
        cfg.section_order = [s for s in dict.fromkeys(order)
                             if s in KNOWN_SECTIONS]
        for section in KNOWN_SECTIONS:  # new sections appear at the end
            if section not in cfg.section_order:
                cfg.section_order.append(section)
        cfg.hidden_sections = [s for s in data.get("hidden_sections", [])
                               if s in KNOWN_SECTIONS]
        widgets = data.get("widgets", [])
        cfg.widgets = [w for w in widgets if w in KNOWN_WIDGETS]
        if len(cfg.widgets) != len(widgets):
            notes.append("dropped unknown widgets")
        cfg.pinned_tools = list(dict.fromkeys(data.get(
            "pinned_tools", DEFAULT_PINNED_TOOLS)))
        theme_raw = data.get("theme", {})
        cfg.theme = HomeTheme(**{k: v for k, v in theme_raw.items()
                                 if k in HomeTheme.__dataclass_fields__})
        for key in ("columns", "density", "greeting_name", "show_greeting",
                    "background_image", "background_dim", "recent_limit"):
            if key in data:
                setattr(cfg, key, data[key])
        cfg.columns = max(1, min(4, int(cfg.columns)))
        cfg.background_dim = max(0.0, min(1.0, float(cfg.background_dim)))
        cfg.recent_limit = max(1, min(100, int(cfg.recent_limit)))
        if cfg.density not in ("comfortable", "compact"):
            cfg.density = "comfortable"
            notes.append("reset unknown density")
        return cfg, notes

    @classmethod
    def reset(cls) -> "HomeConfig":
        return cls()


def _migrate_v1(data: dict) -> dict:
    """v1: {order:[...], hidden:[...], accent:"#...", dark:bool}"""
    theme = {}
    if "accent" in data:
        theme["accent"] = data["accent"]
    if data.get("dark") is False:
        theme.update(background="#f5f5f7", surface="#ffffff",
                     text="#141419", muted_text="#5c5c66")
    return {"version": 2, "section_order": data.get("order", []),
            "hidden_sections": data.get("hidden", []), "theme": theme}
