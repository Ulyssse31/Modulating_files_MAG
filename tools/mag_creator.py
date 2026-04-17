"""
mag_creator.py — Python tool for creating .mag documents
=========================================================

Usage (programmatic):

    from tools.mag_creator import MAGDocument, Page, elements as el

    doc = MAGDocument(title="My Document", author="Jane Smith")
    page = Page(id="p1", title="Introduction")
    page.add(el.heading("Hello, World!", level=1))
    page.add(el.text("This is a **bold** paragraph."))
    page.add(el.math(r"E = mc^2"))
    doc.add_page(page)
    doc.save("output.mag")

Usage (CLI):

    python mag_creator.py --help
    python mag_creator.py demo --output demo.mag
"""

from __future__ import annotations

import argparse
import io
import json
import os
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ─────────────────────────────────────────────────────────────────────────────
# Element builder helpers
# ─────────────────────────────────────────────────────────────────────────────

class elements:
    """Factory class for MAG element descriptors."""

    @staticmethod
    def heading(content: str, level: int = 1, style: dict | None = None) -> dict:
        return {"type": "heading", "level": level, "content": content, **({"style": style} if style else {})}

    @staticmethod
    def text(content: str, style: dict | None = None) -> dict:
        return {"type": "text", "content": content, **({"style": style} if style else {})}

    @staticmethod
    def math(content: str, display: str = "block") -> dict:
        return {"type": "math", "content": content, "display": display}

    @staticmethod
    def image(src: str, alt: str = "", caption: str = "", width: str = "100%") -> dict:
        return {"type": "image", "src": src, "alt": alt, "caption": caption, "width": width}

    @staticmethod
    def code(content: str, language: str = "text") -> dict:
        return {"type": "code", "content": content, "language": language}

    @staticmethod
    def table(headers: list[str], rows: list[list[str]], caption: str = "") -> dict:
        d: dict = {"type": "table", "headers": headers, "rows": rows}
        if caption:
            d["caption"] = caption
        return d

    @staticmethod
    def list_(items: list, ordered: bool = False) -> dict:
        return {"type": "list", "ordered": ordered, "items": items}

    @staticmethod
    def callout(content: str, title: str = "", variant: str = "info") -> dict:
        return {"type": "callout", "variant": variant, "title": title, "content": content}

    @staticmethod
    def divider() -> dict:
        return {"type": "divider"}

    @staticmethod
    def blockquote(content: str, cite: str = "") -> dict:
        d: dict = {"type": "blockquote", "content": content}
        if cite:
            d["cite"] = cite
        return d

    @staticmethod
    def three_d(
        src: str = "",
        caption: str = "",
        width: str = "100%",
        height: str = "360px",
        background: str = "#1a1a2e",
        auto_rotate: bool = True,
        primitive: dict | None = None,
    ) -> dict:
        d: dict = {
            "type": "3d",
            "width": width,
            "height": height,
            "background": background,
            "autoRotate": auto_rotate,
        }
        if src:
            d["src"] = src
        if caption:
            d["caption"] = caption
        if primitive:
            d["primitive"] = primitive
        return d

    @staticmethod
    def primitive_3d(
        shape: str = "box",
        color: str = "#4488ff",
        wireframe: bool = False,
        size: float = 1.0,
        caption: str = "",
        height: str = "360px",
        background: str = "#1a1a2e",
        auto_rotate: bool = True,
    ) -> dict:
        return elements.three_d(
            caption=caption,
            height=height,
            background=background,
            auto_rotate=auto_rotate,
            primitive={"shape": shape, "color": color, "wireframe": wireframe, "size": size},
        )

    @staticmethod
    def video(src: str, caption: str = "", width: str = "100%") -> dict:
        return {"type": "video", "src": src, "caption": caption, "width": width}

    @staticmethod
    def audio(src: str, caption: str = "") -> dict:
        return {"type": "audio", "src": src, "caption": caption}

    @staticmethod
    def annotation(content: str, id_: str = "") -> dict:
        d: dict = {"type": "annotation", "content": content}
        if id_:
            d["id"] = id_
        return d

    @staticmethod
    def columns(*column_elements: list[dict], gap: str = "24px") -> dict:
        cols = [{"elements": list(col)} for col in column_elements]
        return {"type": "columns", "count": len(cols), "gap": gap, "columns": cols}


# ─────────────────────────────────────────────────────────────────────────────
# Page
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Page:
    """Represents a single page in a MAG document."""

    id: str
    title: str = ""
    style: dict = field(default_factory=dict)
    _elements: list[dict] = field(default_factory=list, init=False, repr=False)

    def add(self, element: dict) -> "Page":
        """Add an element to this page and return self for chaining."""
        self._elements.append(element)
        return self

    def to_dict(self) -> dict:
        d: dict = {"id": self.id, "elements": list(self._elements)}
        if self.title:
            d["title"] = self.title
        if self.style:
            d["style"] = self.style
        return d


# ─────────────────────────────────────────────────────────────────────────────
# Theme
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Theme:
    """Encapsulates a MAG theme definition."""

    colors: dict = field(default_factory=dict)
    fonts: dict = field(default_factory=dict)
    typography: dict = field(default_factory=dict)
    layout: dict = field(default_factory=dict)
    dark_mode: dict = field(default_factory=dict)
    custom_css: str = ""

    @classmethod
    def default_light(cls) -> "Theme":
        return cls(
            colors={
                "background": "#ffffff",
                "text": "#222222",
                "heading": "#111111",
                "accent": "#0066cc",
                "link": "#0055aa",
                "code_bg": "#f5f5f5",
                "border": "#dddddd",
            },
            fonts={"body": "Georgia, serif", "heading": "Arial, sans-serif"},
            typography={"base_size": "16px", "line_height": 1.6},
            layout={"max_width": "820px", "padding": "48px"},
        )

    @classmethod
    def dark(cls) -> "Theme":
        t = cls.default_light()
        t.colors.update({"background": "#1e1e1e", "text": "#e0e0e0", "heading": "#ffffff", "code_bg": "#2a2a2a", "border": "#333"})
        return t

    def to_dict(self) -> dict:
        d: dict = {}
        if self.colors:
            d["colors"] = self.colors
        if self.fonts:
            d["fonts"] = self.fonts
        if self.typography:
            d["typography"] = self.typography
        if self.layout:
            d["layout"] = self.layout
        if self.dark_mode:
            d["dark_mode"] = self.dark_mode
        if self.custom_css:
            d["custom_css"] = self.custom_css
        return d


# ─────────────────────────────────────────────────────────────────────────────
# MAGDocument
# ─────────────────────────────────────────────────────────────────────────────

class MAGDocument:
    """
    Builds a .mag ZIP archive programmatically.

    Example::

        doc = MAGDocument(title="Hello World", author="Alice")
        p = Page(id="p1", title="Cover")
        p.add(elements.heading("Hello, World!", level=1))
        doc.add_page(p)
        doc.save("hello.mag")
    """

    MAG_VERSION = "1.0"

    def __init__(
        self,
        title: str,
        author: str = "",
        authors: list[str] | None = None,
        description: str = "",
        language: str = "en",
        theme: Theme | None = None,
        toc: bool = True,
    ) -> None:
        self.title = title
        self.author = author
        self.authors: list[str] = authors or ([author] if author else [])
        self.description = description
        self.language = language
        self.theme: Theme = theme or Theme.default_light()
        self.toc = toc
        self._pages: list[Page] = []
        self._assets: dict[str, bytes] = {}   # archive_path → bytes
        self._cover: str = ""

    # ── pages ──────────────────────────────────────────────────────────── #

    def add_page(self, page: Page) -> "MAGDocument":
        self._pages.append(page)
        return self

    # ── assets ─────────────────────────────────────────────────────────── #

    def add_asset(self, archive_path: str, data: bytes) -> "MAGDocument":
        """Store raw bytes at *archive_path* inside the ZIP."""
        self._assets[archive_path] = data
        return self

    def add_asset_file(self, archive_path: str, file_path: str | Path) -> "MAGDocument":
        """Read a file from disk and store it inside the ZIP."""
        self._assets[archive_path] = Path(file_path).read_bytes()
        return self

    def set_cover(self, archive_path: str) -> "MAGDocument":
        self._cover = archive_path
        return self

    # ── serialisation ──────────────────────────────────────────────────── #

    def _build_manifest(self, page_paths: list[str]) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        d: dict = {
            "mag_version": self.MAG_VERSION,
            "title": self.title,
            "pages": page_paths,
            "language": self.language,
            "created": now,
            "modified": now,
            "toc": self.toc,
        }
        if self.author:
            d["author"] = self.author
        if self.authors:
            d["authors"] = self.authors
        if self.description:
            d["description"] = self.description
        if self._cover:
            d["cover"] = self._cover
        if self.theme:
            d["theme"] = "styles/theme.json"
        return d

    def save(self, output_path: str | Path) -> Path:
        """Write the .mag archive to *output_path* and return the resolved path."""
        output_path = Path(output_path)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Pages
            page_paths: list[str] = []
            for i, page in enumerate(self._pages):
                path = f"pages/page-{i + 1:03d}.json"
                zf.writestr(path, json.dumps(page.to_dict(), ensure_ascii=False, indent=2))
                page_paths.append(path)

            # Manifest
            manifest = self._build_manifest(page_paths)
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

            # Theme
            if self.theme:
                zf.writestr("styles/theme.json", json.dumps(self.theme.to_dict(), ensure_ascii=False, indent=2))

            # Assets
            for apath, data in self._assets.items():
                zf.writestr(apath, data)

        output_path.write_bytes(buf.getvalue())
        return output_path

    def to_bytes(self) -> bytes:
        """Return the .mag archive as a bytes object (useful for testing)."""
        import tempfile
        fd, tmp_str = tempfile.mkstemp(suffix=".mag")
        tmp = Path(tmp_str)
        try:
            import os
            os.close(fd)
            self.save(tmp)
            return tmp.read_bytes()
        finally:
            tmp.unlink(missing_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def _cli_demo(output: str) -> None:
    """Create a feature-rich demo .mag file."""
    el = elements
    doc = MAGDocument(
        title="MAG Format Demo",
        author="MAG Project",
        description="Showcases all features of the .mag document format.",
    )

    # ── Cover page ────────────────────────────────────────────────────── #
    cover = Page(id="cover", title="Cover", style={"background": "#f0f4ff"})
    cover.add(el.heading("MAG Format", level=1, style={"textAlign": "center", "color": "#0066cc", "fontSize": "3em"}))
    cover.add(el.heading("Modulating Archive for Graphics and content", level=3, style={"textAlign": "center", "color": "#555"}))
    cover.add(el.divider())
    cover.add(el.text("A **rich, offline-capable** document format with 3D models, math, and full typographic control.", style={"textAlign": "center", "fontSize": "1.15em"}))
    doc.add_page(cover)

    # ── Text & Typography ─────────────────────────────────────────────── #
    p1 = Page(id="p1", title="Text & Typography")
    p1.add(el.heading("Text & Typography", level=2))
    p1.add(el.text("This page demonstrates **bold text**, *italic text*, ~~strikethrough~~, and `inline code`. You can also include [links](https://example.com) inline."))
    p1.add(el.blockquote("The only way to do great work is to love what you do.", "— Steve Jobs"))
    p1.add(el.callout("This is an **info** callout with a title.", title="💡 Did you know?", variant="info"))
    p1.add(el.callout("Watch out for edge cases!", title="⚠️ Warning", variant="warning"))
    p1.add(el.callout("Something went wrong here.", title="❌ Error", variant="error"))
    p1.add(el.callout("Operation completed successfully.", title="✅ Success", variant="success"))
    doc.add_page(p1)

    # ── Mathematics ───────────────────────────────────────────────────── #
    p2 = Page(id="p2", title="Mathematics")
    p2.add(el.heading("Mathematics", level=2))
    p2.add(el.text("MAG supports full LaTeX math rendering via KaTeX."))
    p2.add(el.math(r"E = mc^2", display="block"))
    p2.add(el.math(r"\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}", display="block"))
    p2.add(el.math(r"\frac{d}{dx}\left[\int_a^x f(t)\,dt\right] = f(x)", display="block"))
    p2.add(el.math(r"\sum_{n=0}^{\infty} \frac{x^n}{n!} = e^x", display="block"))
    p2.add(el.text("Inline math is also supported: the quadratic formula is *x = (−b ± √(b²−4ac)) / 2a*."))
    doc.add_page(p2)

    # ── 3D Models ─────────────────────────────────────────────────────── #
    p3 = Page(id="p3", title="3D Interactive Models")
    p3.add(el.heading("3D Interactive Models", level=2))
    p3.add(el.text("Drag to **rotate**, scroll to **zoom**, right-drag to **pan**."))
    p3.add(el.primitive_3d(shape="box",      color="#4488ff", caption="Rotating cube (drag to interact)", height="320px"))
    p3.add(el.primitive_3d(shape="sphere",   color="#ff6644", caption="Sphere",   height="280px", background="#0d1117"))
    p3.add(el.primitive_3d(shape="torus",    color="#44cc88", caption="Torus",    height="280px", background="#1a0a2e"))
    p3.add(el.primitive_3d(shape="cylinder", color="#ffcc00", caption="Cylinder", height="280px", background="#1a1a1a"))
    p3.add(el.primitive_3d(shape="cone",     color="#ff44aa", caption="Cone",     height="280px", background="#0a1a2e"))
    doc.add_page(p3)

    # ── Tables & Lists ────────────────────────────────────────────────── #
    p4 = Page(id="p4", title="Tables & Lists")
    p4.add(el.heading("Tables & Lists", level=2))
    p4.add(el.table(
        headers=["Element", "Type", "Description"],
        rows=[
            ["heading", "structural", "Hierarchical section title (h1–h6)"],
            ["text",    "content",    "Paragraph with inline Markdown"],
            ["math",    "content",    "LaTeX equation (block or inline)"],
            ["3d",      "media",      "Interactive 3-D model or primitive"],
            ["table",   "content",    "Tabular data with optional caption"],
            ["code",    "content",    "Fenced code block with language badge"],
        ],
        caption="Table 1 — MAG element types",
    ))
    p4.add(el.divider())
    p4.add(el.heading("Unordered List", level=3))
    p4.add(el.list_(["Alpha", "Beta", {"text": "Gamma", "items": ["Gamma-1", "Gamma-2"]}, "Delta"]))
    p4.add(el.heading("Ordered List", level=3))
    p4.add(el.list_(["First step", "Second step", "Third step"], ordered=True))
    doc.add_page(p4)

    # ── Code ─────────────────────────────────────────────────────────── #
    p5 = Page(id="p5", title="Code Blocks")
    p5.add(el.heading("Code Blocks", level=2))
    p5.add(el.code(
        'def fibonacci(n):\n'
        '    """Return the nth Fibonacci number."""\n'
        '    a, b = 0, 1\n'
        '    for _ in range(n):\n'
        '        a, b = b, a + b\n'
        '    return a\n\n'
        'print(fibonacci(10))  # 55',
        language="python",
    ))
    p5.add(el.code(
        '#include <stdio.h>\n\nint main(void) {\n    printf("Hello, MAG!\\n");\n    return 0;\n}',
        language="c",
    ))
    p5.add(el.code(
        'const greeting = (name) => `Hello, ${name}!`;\nconsole.log(greeting("World"));',
        language="javascript",
    ))
    doc.add_page(p5)

    # ── Columns & Layout ─────────────────────────────────────────────── #
    p6 = Page(id="p6", title="Columns & Layout")
    p6.add(el.heading("Columns & Layout", level=2))
    p6.add(el.text("MAG supports multi-column layouts for side-by-side content."))
    p6.add(el.columns(
        [
            el.heading("Left Column", level=3),
            el.text("Content on the left side. Can contain any element type."),
            el.callout("Left-side note.", title="Note", variant="info"),
        ],
        [
            el.heading("Right Column", level=3),
            el.text("Content on the right side. Columns collapse on small screens."),
            el.callout("Right-side note.", title="Note", variant="success"),
        ],
    ))
    p6.add(el.divider())
    p6.add(el.annotation("This is a document annotation — useful for notes and references.", id_="ann-1"))
    doc.add_page(p6)

    path = doc.save(output)
    print(f"✅  Demo saved to: {path}  ({path.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="MAG document creator")
    subparsers = parser.add_subparsers(dest="command")

    demo_cmd = subparsers.add_parser("demo", help="Create a feature-rich demo .mag file")
    demo_cmd.add_argument("--output", "-o", default="demo.mag", help="Output file path")

    args = parser.parse_args()
    if args.command == "demo":
        _cli_demo(args.output)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
