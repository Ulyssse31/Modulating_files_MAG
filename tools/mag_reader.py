"""
mag_reader.py — Inspect and extract .mag documents
====================================================

Usage (CLI):

    python mag_reader.py info    document.mag
    python mag_reader.py extract document.mag --output ./extracted/
    python mag_reader.py pages   document.mag
    python mag_reader.py assets  document.mag
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path


# ─────────────────────────────────────────────────────────────────────────────
# Core reader
# ─────────────────────────────────────────────────────────────────────────────

class MAGReader:
    """Read and inspect a .mag archive without a web browser."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"File not found: {self.path}")
        if not zipfile.is_zipfile(self.path):
            raise ValueError(f"Not a valid ZIP/MAG file: {self.path}")
        self._zf = zipfile.ZipFile(self.path, "r")
        self.manifest = self._load_json("manifest.json")
        if self.manifest is None:
            raise ValueError('"manifest.json" not found at ZIP root.')

    def close(self) -> None:
        self._zf.close()

    def __enter__(self) -> "MAGReader":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    # ── internal helpers ────────────────────────────────────────────────── #

    def _load_json(self, path: str) -> dict | None:
        try:
            with self._zf.open(path) as f:
                return json.load(f)
        except KeyError:
            return None
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON at {path}: {e}") from e

    # ── public API ──────────────────────────────────────────────────────── #

    @property
    def title(self) -> str:
        return self.manifest.get("title", "<untitled>")

    @property
    def mag_version(self) -> str:
        return self.manifest.get("mag_version", "unknown")

    @property
    def page_paths(self) -> list[str]:
        return self.manifest.get("pages", [])

    def list_pages(self) -> list[dict]:
        pages = []
        for path in self.page_paths:
            page = self._load_json(path)
            if page:
                pages.append({"path": path, **page})
        return pages

    def list_assets(self) -> list[str]:
        return [info.filename for info in self._zf.infolist()
                if info.filename.startswith("assets/") and not info.is_dir()]

    def list_all_files(self) -> list[str]:
        return [info.filename for info in self._zf.infolist() if not info.is_dir()]

    def read_file(self, path: str) -> bytes:
        with self._zf.open(path) as f:
            return f.read()

    def extract(self, output_dir: str | Path) -> Path:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        self._zf.extractall(output_dir)
        return output_dir

    def summary(self) -> dict:
        m = self.manifest
        pages = self.list_pages()
        assets = self.list_assets()
        return {
            "file": str(self.path),
            "size_bytes": self.path.stat().st_size,
            "mag_version": self.mag_version,
            "title": self.title,
            "subtitle": m.get("subtitle", ""),
            "author": m.get("author", ""),
            "authors": m.get("authors", []),
            "language": m.get("language", ""),
            "description": m.get("description", ""),
            "created": m.get("created", ""),
            "modified": m.get("modified", ""),
            "page_count": len(pages),
            "asset_count": len(assets),
            "pages": [{"id": p.get("id"), "title": p.get("title"), "path": p.get("path")} for p in pages],
            "assets": assets,
        }


# ─────────────────────────────────────────────────────────────────────────────
# CLI helpers
# ─────────────────────────────────────────────────────────────────────────────

def _print_info(reader: MAGReader) -> None:
    s = reader.summary()
    print(f"\n📄  {s['title']}")
    if s["subtitle"]:
        print(f"    {s['subtitle']}")
    print(f"\n  File        : {s['file']}")
    print(f"  Size        : {s['size_bytes'] / 1024:.1f} KB")
    print(f"  MAG version : {s['mag_version']}")
    if s["author"]:
        print(f"  Author      : {s['author']}")
    if s["authors"]:
        print(f"  Authors     : {', '.join(s['authors'])}")
    if s["language"]:
        print(f"  Language    : {s['language']}")
    if s["description"]:
        print(f"  Description : {s['description']}")
    if s["created"]:
        print(f"  Created     : {s['created']}")
    print(f"\n  Pages  : {s['page_count']}")
    print(f"  Assets : {s['asset_count']}")


def _print_pages(reader: MAGReader) -> None:
    pages = reader.list_pages()
    print(f"\n  {len(pages)} page(s) in {reader.title!r}:\n")
    for i, p in enumerate(pages, 1):
        title = p.get("title") or p.get("id") or f"Page {i}"
        n_el  = len(p.get("elements", []))
        print(f"  {i:3}.  {title:<40}  ({n_el} element(s))  → {p['path']}")


def _print_assets(reader: MAGReader) -> None:
    assets = reader.list_assets()
    if not assets:
        print("  No assets found.")
        return
    print(f"\n  {len(assets)} asset(s):\n")
    for a in sorted(assets):
        try:
            size = len(reader.read_file(a))
            print(f"  {a:<60}  {size / 1024:.1f} KB")
        except Exception:
            print(f"  {a}")


def _extract(reader: MAGReader, output: str) -> None:
    out = reader.extract(output)
    print(f"✅  Extracted to: {out}")
    print(f"    Files: {len(reader.list_all_files())}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and extract .mag documents")
    parser.add_argument("command", choices=["info", "pages", "assets", "extract"])
    parser.add_argument("file", help="Path to .mag file")
    parser.add_argument("--output", "-o", default="./extracted", help="Output directory for extract command")

    args = parser.parse_args()
    try:
        with MAGReader(args.file) as reader:
            if args.command == "info":
                _print_info(reader)
            elif args.command == "pages":
                _print_pages(reader)
            elif args.command == "assets":
                _print_assets(reader)
            elif args.command == "extract":
                _extract(reader, args.output)
    except (FileNotFoundError, ValueError) as e:
        print(f"❌  Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
