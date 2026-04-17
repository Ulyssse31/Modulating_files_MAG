"""
create_demo.py — Generate demo.mag using the MAG Python toolkit
===============================================================

Run from the repository root:

    python examples/create_demo.py
    # => examples/demo.mag

Then open viewer/index.html in your browser and load examples/demo.mag.
"""

import sys
from pathlib import Path

# Allow imports from sibling 'tools' package when run directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.mag_creator import MAGDocument, Page, elements as el, Theme


def build_demo() -> Path:
    # Custom theme — teal accent
    theme = Theme(
        colors={
            "background": "#fdfdfd",
            "text": "#1a1a2e",
            "heading": "#0f3460",
            "accent": "#0077b6",
            "link": "#0077b6",
            "code_bg": "#eef4f8",
            "border": "#cce0ee",
        },
        fonts={
            "body": "Georgia, serif",
            "heading": "\"Segoe UI\", Arial, sans-serif",
        },
        typography={"base_size": "16px", "line_height": 1.7},
        layout={"max_width": "860px", "padding": "52px"},
        dark_mode={
            "background": "#0d1117",
            "text": "#c9d1d9",
            "heading": "#e6edf3",
            "code_bg": "#161b22",
        },
    )

    doc = MAGDocument(
        title="MAG Demo Document",
        authors=["MAG Project Team"],
        description="A comprehensive showcase of .mag format capabilities.",
        language="en",
        theme=theme,
    )

    # ── Cover ────────────────────────────────────────────────────────────── #
    cover = Page(id="cover", title="Cover", style={"background": "#e8f4f8"})
    cover.add(el.heading("📄 MAG Format", level=1, style={"textAlign": "center", "color": "#0077b6", "fontSize": "3.2em", "marginBottom": "0.2em"}))
    cover.add(el.heading("Modulating Archive for Graphics and content", level=3, style={"textAlign": "center", "color": "#555", "fontWeight": "normal"}))
    cover.add(el.divider())
    cover.add(el.text(
        "An **open, offline-capable** document format built for rich interactivity — "
        "3D models, LaTeX mathematics, custom fonts & colours, and much more.",
        style={"textAlign": "center", "fontSize": "1.1em", "color": "#333"},
    ))
    cover.add(el.callout(
        "Open this file in **viewer/index.html** — no internet connection required.",
        title="✈️  Works offline",
        variant="success",
    ))
    doc.add_page(cover)

    # ── Typography ───────────────────────────────────────────────────────── #
    typo = Page(id="typo", title="Text & Typography")
    typo.add(el.heading("Text & Typography", level=2))
    typo.add(el.text(
        "MAG supports rich inline formatting: **bold**, *italic*, ~~strikethrough~~, "
        "`inline code`, and [hyperlinks](https://example.com).",
    ))
    typo.add(el.heading("Blockquotes", level=3))
    typo.add(el.blockquote(
        "The medium is the message.",
        cite="— Marshall McLuhan",
    ))
    typo.add(el.heading("Callouts", level=3))
    typo.add(el.callout("Informational note — great for tips and documentation.", title="💡 Info", variant="info"))
    typo.add(el.callout("Something might go wrong here.", title="⚠️ Warning", variant="warning"))
    typo.add(el.callout("This action cannot be undone!", title="❌ Error", variant="error"))
    typo.add(el.callout("Everything worked perfectly.", title="✅ Success", variant="success"))
    doc.add_page(typo)

    # ── Mathematics ──────────────────────────────────────────────────────── #
    math = Page(id="math", title="Mathematics (LaTeX)")
    math.add(el.heading("Mathematics", level=2))
    math.add(el.text("Full LaTeX rendering is provided by **KaTeX** — available offline once the CDN resources are cached."))
    math.add(el.math(r"E = mc^2"))
    math.add(el.math(r"\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}"))
    math.add(el.math(r"\hat{f}(\xi) = \int_{-\infty}^{\infty} f(x)\,e^{-2\pi i x\xi}\,dx"))
    math.add(el.math(r"\nabla \cdot \mathbf{E} = \frac{\rho}{\varepsilon_0}"))
    math.add(el.math(r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}"))
    math.add(el.text("Inline math: the famous identity is *e^(iπ) + 1 = 0* (displayed inline)."))
    doc.add_page(math)

    # ── 3D Models ────────────────────────────────────────────────────────── #
    models = Page(id="models", title="3D Interactive Models")
    models.add(el.heading("3D Interactive Models", level=2))
    models.add(el.text("Drag to **rotate**, scroll to **zoom**, right-drag to **pan**. Powered by Three.js."))
    models.add(el.primitive_3d(shape="box",      color="#0077b6", caption="Box — drag to orbit",       height="300px", background="#020f1a"))
    models.add(el.primitive_3d(shape="sphere",   color="#f77f00", caption="Sphere",                     height="280px", background="#0d1117"))
    models.add(el.primitive_3d(shape="torus",    color="#4cc9f0", caption="Torus",                      height="280px", background="#10002b"))
    models.add(el.primitive_3d(shape="cylinder", color="#80b918", caption="Cylinder (wireframe)", wireframe=True, height="280px"))
    models.add(el.primitive_3d(shape="cone",     color="#e63946", caption="Cone",                        height="280px", background="#1a0a1a"))
    doc.add_page(models)

    # ── Code & Tables ────────────────────────────────────────────────────── #
    code_page = Page(id="code", title="Code Blocks & Tables")
    code_page.add(el.heading("Code Blocks", level=2))
    code_page.add(el.code(
        "from tools.mag_creator import MAGDocument, Page, elements as el\n\n"
        "doc = MAGDocument(title='My Document', author='Alice')\n"
        "page = Page(id='p1', title='Intro')\n"
        "page.add(el.heading('Hello, MAG!', level=1))\n"
        "page.add(el.math(r'E = mc^2'))\n"
        "doc.add_page(page)\n"
        "doc.save('output.mag')",
        language="python",
    ))
    code_page.add(el.divider())
    code_page.add(el.heading("Tables", level=2))
    code_page.add(el.table(
        headers=["Element type", "Category", "Description"],
        rows=[
            ["heading",   "structural", "Section title h1–h6"],
            ["text",      "content",    "Paragraph + inline Markdown"],
            ["math",      "content",    "LaTeX equation via KaTeX"],
            ["3d",        "media",      "Interactive Three.js model"],
            ["image",     "media",      "Raster/vector image"],
            ["table",     "content",    "Tabular data"],
            ["code",      "content",    "Syntax-highlighted code block"],
            ["list",      "content",    "Ordered or unordered list"],
            ["callout",   "layout",     "Highlighted note/warning/error"],
            ["columns",   "layout",     "Multi-column grid"],
            ["video",     "media",      "Embedded video player"],
            ["audio",     "media",      "Embedded audio player"],
            ["annotation","meta",       "Document annotation / footnote"],
        ],
        caption="Table 1 — MAG element type reference",
    ))
    doc.add_page(code_page)

    # ── Layout ───────────────────────────────────────────────────────────── #
    layout_page = Page(id="layout", title="Layout & Columns")
    layout_page.add(el.heading("Multi-column Layout", level=2))
    layout_page.add(el.text("MAG supports up to 4 columns. Columns collapse to a single column on small screens."))
    layout_page.add(el.columns(
        [
            el.heading("Column A", level=3),
            el.text("Left-side content. Can hold *any* element type including math and 3D."),
            el.math(r"a^2 + b^2 = c^2"),
        ],
        [
            el.heading("Column B", level=3),
            el.text("Right-side content."),
            el.callout("Side-by-side notes!", title="Layout tip", variant="info"),
        ],
    ))
    layout_page.add(el.divider())
    layout_page.add(el.heading("Lists", level=2))
    layout_page.add(el.list_([
        "Offline-capable",
        "3D interactive models",
        {"text": "Math support", "items": ["Inline: x²+y²=r²", "Display: ∫∫∫ dV"]},
        "Custom fonts & colours",
        "ZIP-based open format",
    ]))
    layout_page.add(el.heading("Annotations", level=3))
    layout_page.add(el.annotation("This document was generated by examples/create_demo.py using the MAG Python toolkit.", id_="gen-note"))
    doc.add_page(layout_page)

    out = Path(__file__).parent / "demo.mag"
    doc.save(out)
    print(f"✅  Demo saved → {out}  ({out.stat().st_size / 1024:.1f} KB)")
    print("    Open viewer/index.html in a browser and load this file.")
    return out


if __name__ == "__main__":
    build_demo()
