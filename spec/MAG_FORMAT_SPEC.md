# MAG File Format Specification — Version 1.0

> **MAG** (**M**odulating **A**rchive for **G**raphics and content) is an open,
> offline-capable, highly customisable document format designed as a rich
> alternative to PDF and EPUB.

---

## 1. Overview

| Property | Value |
|---|---|
| File extension | `.mag` |
| Container format | ZIP archive (DEFLATE compression) |
| Content encoding | UTF-8 JSON |
| Binary assets | any MIME type (images, 3D models, fonts, audio, video) |
| Viewer | Any standards-compliant web browser (no server required) |

A `.mag` file is a ZIP archive that contains a mandatory `manifest.json` at its
root, optional style/theme definitions, content pages, and arbitrary binary
assets. Readers must treat unknown fields and element types gracefully (skip and
continue).

---

## 2. Archive Layout

```
document.mag  (ZIP)
├── manifest.json           ← required, always at root
├── styles/
│   └── theme.json          ← optional global theme
├── pages/
│   ├── page-001.json       ← ordered page descriptors
│   ├── page-002.json
│   └── …
└── assets/
    ├── images/             ← PNG, JPG, GIF, WEBP, SVG, …
    ├── models/             ← GLTF / GLB 3-D models
    ├── fonts/              ← WOFF2, WOFF, TTF
    ├── audio/              ← MP3, OGG, WAV
    └── videos/             ← MP4, WEBM
```

---

## 3. manifest.json

```jsonc
{
  // ── required ──────────────────────────────────────────────────────────
  "mag_version": "1.0",           // string  – spec version
  "title":       "Document Title", // string
  "pages": [                      // array<string> – paths inside the ZIP,
    "pages/page-001.json",        //   in reading order
    "pages/page-002.json"
  ],

  // ── recommended ───────────────────────────────────────────────────────
  "subtitle":    "Optional subtitle",
  "author":      "Single Author",       // kept for backwards compat
  "authors":     ["Author A", "Author B"],
  "description": "Short description shown in viewers.",
  "language":    "en",          // BCP 47 language tag
  "created":     "2024-01-01T00:00:00Z", // ISO 8601
  "modified":    "2024-06-15T12:00:00Z",
  "cover":       "assets/images/cover.jpg",  // path inside ZIP

  // ── optional ──────────────────────────────────────────────────────────
  "theme":       "styles/theme.json",   // path inside ZIP
  "toc":         true,                  // boolean – show table of contents
  "page_mode":   "paginated",           // "paginated" | "scroll"
  "metadata": {
    "keywords":  ["science", "interactive"],
    "subject":   "Physics",
    "publisher": "My Publisher",
    "rights":    "CC BY 4.0",
    "identifier": "urn:uuid:…"
  }
}
```

### 3.1 Required fields

| Field | Type | Description |
|---|---|---|
| `mag_version` | string | Must be `"1.0"` for this spec. |
| `title` | string | Document title. |
| `pages` | array\<string\> | Ordered list of page paths inside the ZIP. |

---

## 4. theme.json

All fields are optional; viewers supply sensible defaults.

```jsonc
{
  "colors": {
    "background":  "#ffffff",
    "text":        "#222222",
    "heading":     "#111111",
    "accent":      "#0066cc",
    "link":        "#0055aa",
    "code_bg":     "#f5f5f5",
    "code_text":   "#333333",
    "border":      "#dddddd",
    "callout_info":    "#dbeafe",
    "callout_warning": "#fef9c3",
    "callout_error":   "#fee2e2",
    "callout_success": "#dcfce7"
  },
  "fonts": {
    "body":       "Georgia, serif",
    "heading":    "Arial, sans-serif",
    "monospace":  "\"Courier New\", monospace",
    "custom": [
      {
        "family": "MyFont",
        "src":    "assets/fonts/myfont.woff2",
        "weight": "400",
        "style":  "normal"
      }
    ]
  },
  "typography": {
    "base_size":         "16px",
    "line_height":       1.6,
    "paragraph_spacing": "1em",
    "heading_scale":     1.25
  },
  "layout": {
    "max_width":  "820px",
    "padding":    "48px",
    "column_gap": "24px"
  },
  "dark_mode": {
    "background": "#121212",
    "text":       "#e0e0e0",
    "heading":    "#ffffff",
    "code_bg":    "#1e1e1e"
  },
  "custom_css": "/* injected verbatim into the viewer */"
}
```

---

## 5. Page descriptor (pages/\*.json)

```jsonc
{
  "id":    "page-001",       // string, unique within document
  "title": "Introduction",   // used in TOC & browser tab
  "style": {                 // page-level overrides (optional)
    "background": "#fafafa",
    "columns":    1          // 1..4
  },
  "elements": [ /* see §6 */ ]
}
```

---

## 6. Element types

Every element has the shape:

```jsonc
{
  "type":  "<element-type>",  // required string
  "id":    "elem-1",          // optional, unique within page
  "style": { /* CSS-like overrides */ }  // optional
}
```

Viewers must **silently skip** any `type` they do not recognise.

### 6.1 `heading`

```jsonc
{
  "type":    "heading",
  "level":   1,          // integer 1–6
  "content": "Chapter 1 – Introduction"
}
```

### 6.2 `text`

```jsonc
{
  "type":    "text",
  "content": "Plain text supporting **bold**, *italic*, ~~strikethrough~~,\n`inline code`, and [links](https://example.com).",
  "style":   { "color": "#444", "fontSize": "1.1em", "textAlign": "justify" }
}
```

Inline Markdown syntax is supported within `content`:

| Syntax | Rendering |
|---|---|
| `**text**` or `__text__` | Bold |
| `*text*` or `_text_` | Italic |
| `` `text` `` | Inline code |
| `~~text~~` | Strikethrough |
| `[label](url)` | Hyperlink |
| `\n` | Line break |

### 6.3 `math`

```jsonc
{
  "type":    "math",
  "content": "\\int_{-\\infty}^{\\infty} e^{-x^2}\\,dx = \\sqrt{\\pi}",
  "display": "block"   // "block" (default) | "inline"
}
```

Content is LaTeX. Rendered by KaTeX (no internet required when offline bundle is
used).

### 6.4 `3d`

```jsonc
{
  "type":        "3d",
  "src":         "assets/models/molecule.glb", // GLTF/GLB path in ZIP
  "caption":     "Interactive 3-D model – drag to rotate",
  "width":       "100%",
  "height":      "420px",
  "background":  "#1a1a2e",
  "autoRotate":  true,
  "wireframe":   false,

  // ── Inline primitive (no external file needed) ──────────────────────
  "primitive": {
    "shape":     "box",      // "box" | "sphere" | "cylinder" | "torus" | "cone"
    "color":     "#4488ff",
    "wireframe": false,
    "size":      1.0
  }
}
```

When `src` is present the viewer loads the GLTF/GLB binary from the archive.
When only `primitive` is specified the viewer generates the geometry procedurally.
The viewer provides mouse/touch orbit, zoom, and pan controls.

### 6.5 `image`

```jsonc
{
  "type":    "image",
  "src":     "assets/images/photo.jpg",
  "alt":     "Descriptive alt text",
  "caption": "Figure 1 – Overview",
  "width":   "80%"
}
```

### 6.6 `table`

```jsonc
{
  "type":    "table",
  "caption": "Table 1 – Results",
  "headers": ["Name", "Value", "Unit"],
  "rows": [
    ["Alpha", "1.23", "m/s"],
    ["Beta",  "4.56", "kg"]
  ]
}
```

### 6.7 `code`

```jsonc
{
  "type":     "code",
  "language": "python",
  "content":  "def greet(name):\n    return f'Hello, {name}!'"
}
```

Syntax highlighting is applied when the viewer supports it.

### 6.8 `list`

```jsonc
{
  "type":    "list",
  "ordered": false,
  "items": [
    "First item",
    { "text": "Nested", "items": ["A", "B"] }
  ]
}
```

### 6.9 `callout`

```jsonc
{
  "type":    "callout",
  "variant": "info",      // "info" | "warning" | "error" | "success"
  "title":   "Note",
  "content": "This is an informational callout."
}
```

### 6.10 `divider`

```jsonc
{ "type": "divider" }
```

### 6.11 `columns`

```jsonc
{
  "type":    "columns",
  "count":   2,
  "gap":     "24px",
  "columns": [
    { "elements": [ /* nested elements */ ] },
    { "elements": [ /* nested elements */ ] }
  ]
}
```

### 6.12 `video`

```jsonc
{
  "type":    "video",
  "src":     "assets/videos/intro.mp4",
  "caption": "Introduction video",
  "width":   "100%",
  "loop":    false,
  "autoplay": false
}
```

### 6.13 `audio`

```jsonc
{
  "type":    "audio",
  "src":     "assets/audio/narration.mp3",
  "caption": "Listen to the narration"
}
```

### 6.14 `blockquote`

```jsonc
{
  "type":    "blockquote",
  "content": "The only source of knowledge is experience.",
  "cite":    "— Albert Einstein"
}
```

### 6.15 `annotation`

```jsonc
{
  "type":    "annotation",
  "id":      "ann-1",
  "content": "This definition is further explored in Chapter 3."
}
```

---

## 7. Style object reference

The `style` object on any element accepts the following CSS-compatible keys:

| Key | Type | Example |
|---|---|---|
| `color` | CSS color | `"#ff0000"`, `"red"` |
| `background` | CSS color | `"#f0f0f0"` |
| `fontSize` | CSS size | `"1.2em"`, `"18px"` |
| `fontFamily` | string | `"Georgia, serif"` |
| `fontWeight` | string/number | `"bold"`, `700` |
| `fontStyle` | string | `"italic"` |
| `textAlign` | string | `"center"` |
| `textDecoration` | string | `"underline"` |
| `lineHeight` | number | `1.8` |
| `letterSpacing` | CSS size | `"0.05em"` |
| `margin` | CSS box | `"0 0 1em 0"` |
| `padding` | CSS box | `"16px"` |
| `border` | CSS border | `"1px solid #ccc"` |
| `borderRadius` | CSS size | `"8px"` |
| `width` | CSS size | `"80%"`, `"600px"` |
| `maxWidth` | CSS size | `"100%"` |
| `opacity` | 0–1 | `0.8` |

---

## 8. Versioning & Compatibility

* Readers encountering `mag_version > "1.0"` **should** warn the user but
  **must not** refuse to open the file.
* All future versions will remain backward-compatible at the element level.
* Experimental features **must** be placed under a key starting with `x_`
  (e.g., `"x_animation": {…}`).

---

## 9. Security Considerations

* Viewers **must not** execute `<script>` content found in `custom_css` or any
  text field.
* External URLs in hyperlinks **should** open in a new tab/window with
  `rel="noopener noreferrer"`.
* Viewers **should** sandbox `<video>` and `<audio>` elements.
* GLTF/GLB files are rendered via WebGL and do not execute arbitrary code.

---

*End of MAG Format Specification v1.0*
