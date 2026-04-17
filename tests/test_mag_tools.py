"""
tests/test_mag_tools.py — Tests for MAG Python toolkit
=======================================================

Run with:  pytest tests/ -v
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest

# Add repo root to path so imports work regardless of working directory
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.mag_creator import MAGDocument, Page, Theme, elements as el
from tools.mag_reader import MAGReader
from tools.mag_validator import MAGValidator


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def make_simple_doc(title: str = "Test Doc") -> MAGDocument:
    doc = MAGDocument(title=title, author="Tester")
    p = Page(id="p1", title="Page 1")
    p.add(el.heading("Hello", level=1))
    p.add(el.text("World"))
    doc.add_page(p)
    return doc


def doc_to_zip(doc: MAGDocument) -> zipfile.ZipFile:
    data = doc.to_bytes()
    return zipfile.ZipFile(io.BytesIO(data), "r")


# ─────────────────────────────────────────────────────────────────────────────
# MAGDocument / mag_creator tests
# ─────────────────────────────────────────────────────────────────────────────

class TestMAGDocument:
    def test_to_bytes_returns_bytes(self):
        doc = make_simple_doc()
        data = doc.to_bytes()
        assert isinstance(data, bytes)
        assert len(data) > 0

    def test_is_valid_zip(self):
        doc = make_simple_doc()
        data = doc.to_bytes()
        assert zipfile.is_zipfile(io.BytesIO(data))

    def test_manifest_present(self):
        doc = make_simple_doc()
        zf = doc_to_zip(doc)
        assert "manifest.json" in zf.namelist()

    def test_manifest_content(self):
        doc = make_simple_doc("My Title")
        zf = doc_to_zip(doc)
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["title"] == "My Title"
        assert manifest["mag_version"] == "1.0"
        assert isinstance(manifest["pages"], list)
        assert len(manifest["pages"]) == 1

    def test_page_file_present(self):
        doc = make_simple_doc()
        zf = doc_to_zip(doc)
        manifest = json.loads(zf.read("manifest.json"))
        for page_path in manifest["pages"]:
            assert page_path in zf.namelist(), f"Missing page: {page_path}"

    def test_theme_file_present(self):
        doc = make_simple_doc()
        zf = doc_to_zip(doc)
        assert "styles/theme.json" in zf.namelist()

    def test_theme_json_valid(self):
        doc = make_simple_doc()
        zf = doc_to_zip(doc)
        theme = json.loads(zf.read("styles/theme.json"))
        assert isinstance(theme, dict)

    def test_multiple_pages(self):
        doc = MAGDocument(title="Multi-page")
        for i in range(5):
            p = Page(id=f"p{i}", title=f"Page {i}")
            p.add(el.text(f"Content {i}"))
            doc.add_page(p)
        zf = doc_to_zip(doc)
        manifest = json.loads(zf.read("manifest.json"))
        assert len(manifest["pages"]) == 5

    def test_page_elements_serialised(self):
        doc = MAGDocument(title="Elements")
        p = Page(id="p1", title="P1")
        p.add(el.heading("Title", level=2))
        p.add(el.text("Body text"))
        p.add(el.math(r"E=mc^2"))
        p.add(el.code("print('hi')", language="python"))
        p.add(el.divider())
        doc.add_page(p)
        zf = doc_to_zip(doc)
        manifest = json.loads(zf.read("manifest.json"))
        page = json.loads(zf.read(manifest["pages"][0]))
        types = [e["type"] for e in page["elements"]]
        assert types == ["heading", "text", "math", "code", "divider"]

    def test_save_to_file(self, tmp_path):
        doc = make_simple_doc()
        output = tmp_path / "out.mag"
        result = doc.save(output)
        assert result == output
        assert output.exists()
        assert output.stat().st_size > 0

    def test_add_asset(self):
        doc = make_simple_doc()
        doc.add_asset("assets/images/test.png", b"\x89PNG\r\n\x1a\n")
        zf = doc_to_zip(doc)
        assert "assets/images/test.png" in zf.namelist()
        assert zf.read("assets/images/test.png") == b"\x89PNG\r\n\x1a\n"

    def test_chaining(self):
        doc = MAGDocument(title="Chain")
        page = Page(id="p1")
        # add() should return self for chaining
        result = page.add(el.text("a")).add(el.text("b"))
        assert result is page
        assert len(page._elements) == 2

    def test_author_fields(self):
        doc = MAGDocument(title="T", authors=["Alice", "Bob"])
        zf = doc_to_zip(doc)
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["authors"] == ["Alice", "Bob"]

    def test_dark_theme(self):
        theme = Theme.dark()
        assert theme.colors["background"] == "#1e1e1e"
        doc = MAGDocument(title="Dark", theme=theme)
        doc.add_page(Page(id="p1").add(el.text("hi")))
        data = doc.to_bytes()
        assert zipfile.is_zipfile(io.BytesIO(data))


# ─────────────────────────────────────────────────────────────────────────────
# Element builders
# ─────────────────────────────────────────────────────────────────────────────

class TestElements:
    def test_heading_type(self):
        assert el.heading("T", level=3)["type"] == "heading"
        assert el.heading("T", level=3)["level"] == 3
        assert el.heading("T")["content"] == "T"

    def test_text_type(self):
        elem = el.text("hello")
        assert elem["type"] == "text"
        assert elem["content"] == "hello"

    def test_math_display(self):
        m = el.math(r"\pi", display="inline")
        assert m["type"] == "math"
        assert m["display"] == "inline"

    def test_code(self):
        c = el.code("x = 1", language="python")
        assert c["type"] == "code"
        assert c["language"] == "python"

    def test_table(self):
        t = el.table(["A", "B"], [["1", "2"]])
        assert t["type"] == "table"
        assert t["headers"] == ["A", "B"]
        assert t["rows"] == [["1", "2"]]

    def test_callout_variant(self):
        c = el.callout("msg", variant="warning")
        assert c["variant"] == "warning"

    def test_primitive_3d(self):
        p = el.primitive_3d(shape="sphere", color="#ff0000")
        assert p["type"] == "3d"
        assert p["primitive"]["shape"] == "sphere"
        assert p["primitive"]["color"] == "#ff0000"

    def test_columns(self):
        cols = el.columns([el.text("A")], [el.text("B")])
        assert cols["type"] == "columns"
        assert cols["count"] == 2
        assert len(cols["columns"]) == 2

    def test_list_ordered(self):
        lst = el.list_(["a", "b"], ordered=True)
        assert lst["ordered"] is True

    def test_divider(self):
        assert el.divider() == {"type": "divider"}

    def test_blockquote(self):
        bq = el.blockquote("quote text", cite="Author")
        assert bq["type"] == "blockquote"
        assert bq["cite"] == "Author"

    def test_annotation(self):
        ann = el.annotation("note", id_="n1")
        assert ann["type"] == "annotation"
        assert ann["id"] == "n1"

    def test_style_passed(self):
        h = el.heading("X", level=1, style={"color": "red"})
        assert h["style"]["color"] == "red"

    def test_no_style_key_when_none(self):
        h = el.heading("X", level=1)
        assert "style" not in h


# ─────────────────────────────────────────────────────────────────────────────
# MAGReader tests
# ─────────────────────────────────────────────────────────────────────────────

class TestMAGReader:
    def _make_file(self, tmp_path) -> Path:
        doc = make_simple_doc("Reader Test")
        path = tmp_path / "test.mag"
        doc.save(path)
        return path

    def test_open_and_title(self, tmp_path):
        path = self._make_file(tmp_path)
        with MAGReader(path) as r:
            assert r.title == "Reader Test"

    def test_mag_version(self, tmp_path):
        path = self._make_file(tmp_path)
        with MAGReader(path) as r:
            assert r.mag_version == "1.0"

    def test_page_count(self, tmp_path):
        path = self._make_file(tmp_path)
        with MAGReader(path) as r:
            assert len(r.list_pages()) == 1

    def test_page_has_elements(self, tmp_path):
        path = self._make_file(tmp_path)
        with MAGReader(path) as r:
            pages = r.list_pages()
            assert len(pages[0]["elements"]) == 2

    def test_summary_keys(self, tmp_path):
        path = self._make_file(tmp_path)
        with MAGReader(path) as r:
            s = r.summary()
        assert "title" in s
        assert "page_count" in s
        assert "asset_count" in s
        assert "mag_version" in s

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            MAGReader("/tmp/nonexistent_xyzabc.mag")

    def test_not_a_zip(self, tmp_path):
        bad = tmp_path / "bad.mag"
        bad.write_bytes(b"this is not a zip file")
        with pytest.raises(ValueError, match="ZIP"):
            MAGReader(bad)

    def test_extract(self, tmp_path):
        path = self._make_file(tmp_path)
        out = tmp_path / "extracted"
        with MAGReader(path) as r:
            r.extract(out)
        assert (out / "manifest.json").exists()

    def test_list_assets_empty(self, tmp_path):
        path = self._make_file(tmp_path)
        with MAGReader(path) as r:
            assert r.list_assets() == []

    def test_list_assets_with_asset(self, tmp_path):
        doc = make_simple_doc()
        doc.add_asset("assets/images/img.png", b"\x89PNG")
        path = tmp_path / "assets.mag"
        doc.save(path)
        with MAGReader(path) as r:
            assert "assets/images/img.png" in r.list_assets()


# ─────────────────────────────────────────────────────────────────────────────
# MAGValidator tests
# ─────────────────────────────────────────────────────────────────────────────

class TestMAGValidator:
    def _save_doc(self, tmp_path, doc: MAGDocument, name: str = "test.mag") -> Path:
        path = tmp_path / name
        doc.save(path)
        return path

    def test_valid_doc_no_errors(self, tmp_path):
        path = self._save_doc(tmp_path, make_simple_doc())
        v = MAGValidator(path)
        issues = v.validate()
        assert v.errors == [], [str(i) for i in v.errors]

    def test_file_not_found(self):
        v = MAGValidator("/tmp/no_such_file_xyz.mag")
        issues = v.validate()
        assert any(i.severity == "ERROR" for i in issues)

    def test_missing_manifest(self, tmp_path):
        # Build a ZIP without manifest.json
        path = tmp_path / "no_manifest.mag"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("pages/page-001.json", json.dumps({"id": "p1", "elements": []}))
        path.write_bytes(buf.getvalue())
        v = MAGValidator(path)
        issues = v.validate()
        assert any("manifest.json" in i.message for i in v.errors)

    def test_missing_required_fields(self, tmp_path):
        path = tmp_path / "missing.mag"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            # manifest with no 'title' or 'pages'
            zf.writestr("manifest.json", json.dumps({"mag_version": "1.0"}))
        path.write_bytes(buf.getvalue())
        v = MAGValidator(path)
        v.validate()
        msgs = " ".join(i.message for i in v.errors)
        assert "title" in msgs
        assert "pages" in msgs

    def test_missing_page_file(self, tmp_path):
        path = tmp_path / "missing_page.mag"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("manifest.json", json.dumps({
                "mag_version": "1.0",
                "title": "T",
                "pages": ["pages/nonexistent.json"],
            }))
        path.write_bytes(buf.getvalue())
        v = MAGValidator(path)
        v.validate()
        assert any("nonexistent" in i.message for i in v.errors)

    def test_invalid_heading_level(self, tmp_path):
        doc = MAGDocument(title="T", author="A")
        p = Page(id="p1", title="P1")
        # Manually inject a bad element
        bad_el = {"type": "heading", "level": 99, "content": "X"}
        p._elements.append(bad_el)
        doc.add_page(p)
        path = self._save_doc(tmp_path, doc)
        v = MAGValidator(path)
        v.validate()
        assert any("level" in i.message for i in v.errors)

    def test_unknown_element_type_is_warning(self, tmp_path):
        doc = MAGDocument(title="T", author="A")
        p = Page(id="p1")
        p._elements.append({"type": "unknown_xyz"})
        doc.add_page(p)
        path = self._save_doc(tmp_path, doc)
        v = MAGValidator(path)
        v.validate()
        assert any("unknown_xyz" in i.message for i in v.warnings)
        # Should not be an error
        assert all("unknown_xyz" not in i.message for i in v.errors)

    def test_experimental_x_type_no_warning(self, tmp_path):
        doc = MAGDocument(title="T", author="A")
        p = Page(id="p1")
        p._elements.append({"type": "x_custom_chart"})
        doc.add_page(p)
        path = self._save_doc(tmp_path, doc)
        v = MAGValidator(path)
        v.validate()
        # x_ prefix should not trigger unknown-type warning
        assert not any("x_custom_chart" in i.message for i in v.warnings)

    def test_valid_full_doc(self, tmp_path):
        """All common element types should produce zero errors."""
        doc = MAGDocument(title="Full", author="A")
        p = Page(id="p1", title="Full Page")
        p.add(el.heading("H1", level=1))
        p.add(el.text("Some **text** here."))
        p.add(el.math(r"\pi r^2"))
        p.add(el.code("x = 1", language="python"))
        p.add(el.table(["A", "B"], [["1", "2"]]))
        p.add(el.list_(["x", "y"]))
        p.add(el.callout("note", title="Note", variant="info"))
        p.add(el.divider())
        p.add(el.blockquote("quote", cite="Author"))
        p.add(el.annotation("annotation"))
        p.add(el.primitive_3d())
        doc.add_page(p)
        path = self._save_doc(tmp_path, doc)
        v = MAGValidator(path)
        v.validate()
        assert v.errors == [], [str(i) for i in v.errors]

    def test_no_author_generates_warning(self, tmp_path):
        doc = MAGDocument(title="NoAuthor")
        p = Page(id="p1")
        p.add(el.text("hi"))
        doc.add_page(p)
        path = self._save_doc(tmp_path, doc)
        v = MAGValidator(path)
        v.validate()
        assert any("author" in i.message.lower() for i in v.warnings)


# ─────────────────────────────────────────────────────────────────────────────
# Round-trip integration test
# ─────────────────────────────────────────────────────────────────────────────

class TestRoundTrip:
    def test_write_and_read(self, tmp_path):
        """Write a document and read it back; content should survive."""
        doc = MAGDocument(title="Round Trip", authors=["Alice", "Bob"], language="fr")
        p = Page(id="p1", title="Ma Page")
        p.add(el.heading("Bonjour", level=1))
        p.add(el.math(r"\alpha + \beta = \gamma"))
        p.add(el.table(["X", "Y"], [["a", "b"], ["c", "d"]]))
        doc.add_page(p)
        path = doc.save(tmp_path / "roundtrip.mag")

        with MAGReader(path) as r:
            assert r.title == "Round Trip"
            assert r.manifest["authors"] == ["Alice", "Bob"]
            assert r.manifest["language"] == "fr"
            pages = r.list_pages()
            assert len(pages) == 1
            assert pages[0]["title"] == "Ma Page"
            types = [e["type"] for e in pages[0]["elements"]]
            assert "heading" in types
            assert "math" in types
            assert "table" in types

    def test_demo_script_creates_valid_file(self, tmp_path):
        """The demo creation script produces a validatable .mag file."""
        import importlib.util
        demo_path = Path(__file__).parent.parent / "examples" / "create_demo.py"
        spec = importlib.util.spec_from_file_location("create_demo", demo_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        saved = mod.build_demo()  # saves to examples/demo.mag and returns Path

        v = MAGValidator(saved)
        issues = v.validate()
        assert v.errors == [], [str(i) for i in v.errors]
