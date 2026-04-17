# MAG — Modulating Archive for Graphics and content

**MAG** is an open, offline-capable, highly customisable document format
designed as a feature-rich alternative to PDF and EPUB.

> **File extension:** `.mag` &nbsp;|&nbsp;
> **Container:** ZIP archive &nbsp;|&nbsp;
> **Content:** UTF-8 JSON pages + binary assets

---

## ✨ Features

| Feature | Details |
|---|---|
| 🧮 **LaTeX Math** | Full KaTeX support — inline and display equations |
| 🧊 **3D Interactive Models** | Drag/zoom/pan GLTF/GLB models or inline primitives (Three.js) |
| 🎨 **Custom Themes** | Per-document colours, fonts, line-height, max-width |
| ✈️ **Offline Ready** | Web viewer is a static HTML file; no server required |
| 📊 **Rich Content** | Headings, text, tables, code blocks, callouts, multi-column layout |
| 🎬 **Media** | Embedded images, audio, and video |
| 📖 **Navigation** | Sidebar TOC, dark-mode toggle, zoom, print |
| 🔧 **Open Format** | ZIP + JSON — author with Python, read with any ZIP tool |

---

## 📂 Repository Layout

```
.
├── spec/
│   └── MAG_FORMAT_SPEC.md      # Full format specification (v1.0)
├── viewer/
│   ├── index.html              # Offline-capable web viewer
│   ├── mag-viewer.js           # Viewer core logic
│   └── mag-viewer.css          # Viewer styles
├── tools/
│   ├── mag_creator.py          # Python: create .mag documents
│   ├── mag_reader.py           # Python: inspect / extract .mag documents
│   ├── mag_validator.py        # Python: validate against the spec
│   └── requirements.txt
├── examples/
│   └── create_demo.py          # Generates a feature-rich demo.mag
└── tests/
    └── test_mag_tools.py       # 50 pytest tests
```

---

## 🚀 Quick Start

### 1 — Open an existing `.mag` file

Open `viewer/index.html` in any modern browser (Chrome, Firefox, Edge, Safari).
Click **Open .mag** or drag-and-drop a `.mag` file onto the page.

### 2 — Generate the demo document

```bash
python examples/create_demo.py
# => examples/demo.mag
```

Open `viewer/index.html` and load `examples/demo.mag` to see all features.

### 3 — Create your own document

```python
from tools.mag_creator import MAGDocument, Page, elements as el

doc = MAGDocument(
    title="My First Document",
    author="Alice Smith",
    description="Demonstrating the MAG format.",
)

# Cover page
cover = Page(id="cover", title="Cover")
cover.add(el.heading("Hello, MAG!", level=1))
cover.add(el.text("A **rich**, offline-capable document."))
doc.add_page(cover)

# Math page
math_page = Page(id="math", title="Mathematics")
math_page.add(el.math(r"\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}"))
doc.add_page(math_page)

# 3-D page
model_page = Page(id="3d", title="3D")
model_page.add(el.primitive_3d(shape="torus", color="#4cc9f0", caption="Interactive torus"))
doc.add_page(model_page)

doc.save("output.mag")
```

### 4 — Inspect a document

```bash
python tools/mag_reader.py info    document.mag
python tools/mag_reader.py pages   document.mag
python tools/mag_reader.py assets  document.mag
python tools/mag_reader.py extract document.mag --output ./out/
```

### 5 — Validate a document

```bash
python tools/mag_validator.py document.mag
python tools/mag_validator.py document.mag --strict   # warnings = errors
python tools/mag_validator.py document.mag --json     # machine-readable output
```

---

## 🧩 Element Types at a Glance

| Type | Description |
|---|---|
| `heading` | h1–h6 section heading |
| `text` | Paragraph with **bold**, *italic*, `code`, ~~strike~~, [links] |
| `math` | LaTeX equation (block or inline, rendered by KaTeX) |
| `3d` | Interactive Three.js scene — GLTF/GLB or built-in primitive |
| `image` | Raster/vector image with optional caption |
| `table` | Tabular data with header row and optional caption |
| `code` | Syntax-highlighted code block |
| `list` | Ordered or unordered list, supports nesting |
| `callout` | Highlighted note (info / warning / error / success) |
| `blockquote` | Pull-quote with optional citation |
| `divider` | Horizontal rule |
| `columns` | 2–4 column grid layout |
| `video` | Embedded HTML5 video player |
| `audio` | Embedded HTML5 audio player |
| `annotation` | Document footnote / annotation |

---

## 📐 Format Overview

A `.mag` file is a **ZIP archive** containing:

```
document.mag  (ZIP)
├── manifest.json       ← required metadata + page list
├── styles/theme.json   ← optional global theme
├── pages/
│   ├── page-001.json   ← page content (JSON array of elements)
│   └── …
└── assets/
    ├── images/
    ├── models/         ← GLTF / GLB 3-D models
    ├── fonts/
    ├── audio/
    └── videos/
```

See [`spec/MAG_FORMAT_SPEC.md`](spec/MAG_FORMAT_SPEC.md) for the complete specification.

---

## 🧪 Running Tests

```bash
pip install pytest
pytest tests/ -v
```

All 50 tests should pass.

---

## 📄 Licence

See [LICENSE](LICENSE).

