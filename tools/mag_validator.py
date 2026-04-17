"""
mag_validator.py — Validate .mag files against the v1.0 specification
=======================================================================

Returns exit code 0 on success, 1 on errors, 2 on warnings-only.

Usage:
    python mag_validator.py document.mag
    python mag_validator.py document.mag --strict
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

KNOWN_ELEMENT_TYPES = {
    "heading", "text", "math", "3d", "image", "table", "code",
    "list", "callout", "divider", "blockquote", "columns",
    "video", "audio", "annotation",
}

CALLOUT_VARIANTS = {"info", "warning", "error", "success"}


# ─────────────────────────────────────────────────────────────────────────────
# Issue helpers
# ─────────────────────────────────────────────────────────────────────────────

class Issue:
    def __init__(self, severity: str, path: str, message: str) -> None:
        self.severity = severity   # "ERROR" | "WARNING" | "INFO"
        self.path = path
        self.message = message

    def __str__(self) -> str:
        icon = {"ERROR": "❌", "WARNING": "⚠️", "INFO": "ℹ️"}.get(self.severity, "·")
        return f"  {icon} [{self.severity}] {self.path}: {self.message}"


# ─────────────────────────────────────────────────────────────────────────────
# Validator
# ─────────────────────────────────────────────────────────────────────────────

class MAGValidator:
    """Validates a .mag file and returns a list of Issue objects."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.issues: list[Issue] = []

    def _err(self, location: str, msg: str) -> None:
        self.issues.append(Issue("ERROR", location, msg))

    def _warn(self, location: str, msg: str) -> None:
        self.issues.append(Issue("WARNING", location, msg))

    def _info(self, location: str, msg: str) -> None:
        self.issues.append(Issue("INFO", location, msg))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "ERROR"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "WARNING"]

    def validate(self) -> list[Issue]:
        self.issues = []
        if not self.path.exists():
            self._err("file", f"File not found: {self.path}")
            return self.issues

        if not zipfile.is_zipfile(self.path):
            self._err("file", "Not a valid ZIP archive.")
            return self.issues

        with zipfile.ZipFile(self.path, "r") as zf:
            all_files = {info.filename for info in zf.infolist() if not info.is_dir()}

            # ── manifest ─────────────────────────────────────────────── #
            if "manifest.json" not in all_files:
                self._err("manifest.json", "Missing required 'manifest.json' at ZIP root.")
                return self.issues

            try:
                manifest = json.loads(zf.read("manifest.json"))
            except json.JSONDecodeError as e:
                self._err("manifest.json", f"Invalid JSON: {e}")
                return self.issues

            self._validate_manifest(manifest, all_files, zf)

        return self.issues

    def _validate_manifest(
        self, m: dict, all_files: set[str], zf: zipfile.ZipFile
    ) -> None:
        loc = "manifest.json"

        # Required fields
        if "mag_version" not in m:
            self._err(loc, "Missing required field: 'mag_version'.")
        else:
            if m["mag_version"] != "1.0":
                self._warn(loc, f"mag_version '{m['mag_version']}' is not '1.0'; compatibility not guaranteed.")

        if "title" not in m:
            self._err(loc, "Missing required field: 'title'.")
        elif not isinstance(m["title"], str) or not m["title"].strip():
            self._err(loc, "'title' must be a non-empty string.")

        if "pages" not in m:
            self._err(loc, "Missing required field: 'pages'.")
        elif not isinstance(m["pages"], list) or len(m["pages"]) == 0:
            self._err(loc, "'pages' must be a non-empty array.")
        else:
            for page_path in m["pages"]:
                if page_path not in all_files:
                    self._err(loc, f"Page path not found in archive: '{page_path}'.")
                else:
                    try:
                        page = json.loads(zf.read(page_path))
                        self._validate_page(page, page_path, all_files)
                    except json.JSONDecodeError as e:
                        self._err(page_path, f"Invalid JSON: {e}")

        # Recommended fields
        if "author" not in m and "authors" not in m:
            self._warn(loc, "No 'author' or 'authors' field; consider adding authorship metadata.")
        if "language" not in m:
            self._warn(loc, "No 'language' field; consider adding a BCP 47 language tag.")

        # Optional asset references
        for field in ("cover", "theme"):
            val = m.get(field)
            if val and val not in all_files:
                self._warn(loc, f"Referenced file not found in archive: '{field}': '{val}'.")

    def _validate_page(self, p: dict, path: str, all_files: set[str]) -> None:
        if "id" not in p:
            self._warn(path, "Page missing 'id' field.")
        if "elements" not in p:
            self._warn(path, "Page has no 'elements' array.")
        elif not isinstance(p["elements"], list):
            self._err(path, "'elements' must be an array.")
        else:
            for i, el in enumerate(p["elements"]):
                self._validate_element(el, f"{path}#elements[{i}]", all_files)

    def _validate_element(self, el: dict, path: str, all_files: set[str]) -> None:
        if not isinstance(el, dict):
            self._err(path, "Element must be a JSON object.")
            return

        etype = el.get("type")
        if not etype:
            self._err(path, "Element missing 'type' field.")
            return

        if etype not in KNOWN_ELEMENT_TYPES and not str(etype).startswith("x_"):
            self._warn(path, f"Unknown element type '{etype}'. Viewers will skip it.")

        # Type-specific validation
        if etype == "heading":
            lvl = el.get("level")
            if lvl is None:
                self._warn(path, "Heading missing 'level'.")
            elif not isinstance(lvl, int) or not 1 <= lvl <= 6:
                self._err(path, f"Heading 'level' must be integer 1–6, got {lvl!r}.")
            if "content" not in el:
                self._warn(path, "Heading missing 'content'.")

        elif etype == "text":
            if "content" not in el:
                self._warn(path, "Text element missing 'content'.")

        elif etype == "math":
            if "content" not in el:
                self._err(path, "Math element missing 'content'.")
            disp = el.get("display", "block")
            if disp not in ("block", "inline"):
                self._warn(path, f"Math 'display' should be 'block' or 'inline', got {disp!r}.")

        elif etype == "3d":
            if "src" not in el and "primitive" not in el:
                self._warn(path, "3D element has neither 'src' nor 'primitive'; a default will be shown.")
            if "src" in el and el["src"] not in all_files:
                self._warn(path, f"3D model file not found in archive: '{el['src']}'.")

        elif etype == "image":
            if "src" not in el:
                self._err(path, "Image element missing 'src'.")
            elif el["src"] not in all_files:
                self._warn(path, f"Image file not found in archive: '{el['src']}'.")

        elif etype == "callout":
            variant = el.get("variant", "info")
            if variant not in CALLOUT_VARIANTS:
                self._warn(path, f"Callout 'variant' should be one of {CALLOUT_VARIANTS}, got {variant!r}.")

        elif etype == "columns":
            cols = el.get("columns")
            if not isinstance(cols, list):
                self._err(path, "Columns element missing 'columns' array.")
            else:
                for j, col in enumerate(cols):
                    for k, child in enumerate(col.get("elements", [])):
                        self._validate_element(child, f"{path}/columns[{j}]/elements[{k}]", all_files)


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a .mag file")
    parser.add_argument("file", help="Path to .mag file")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output issues as JSON")
    args = parser.parse_args()

    v = MAGValidator(args.file)
    issues = v.validate()

    if args.as_json:
        print(json.dumps([{"severity": i.severity, "path": i.path, "message": i.message} for i in issues], indent=2))
    else:
        if not issues:
            print(f"✅  {args.file}: No issues found.")
        else:
            print(f"\nValidation results for: {args.file}\n")
            for issue in issues:
                print(issue)
            print()
            n_err  = len(v.errors)
            n_warn = len(v.warnings)
            if n_err:
                print(f"  {n_err} error(s), {n_warn} warning(s)")
            else:
                print(f"  0 errors, {n_warn} warning(s)")

    if v.errors:
        sys.exit(1)
    if args.strict and v.warnings:
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
