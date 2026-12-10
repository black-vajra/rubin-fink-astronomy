"""Normalize references to privately constructed scientific products."""

import hashlib
import html
import json
import os
import re
import stat

from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit


RECEIPT = "RELOCATION.json"

TEXT_SUFFIXES = {
    ".json", ".html", ".md", ".log", ".csv"
}


class RelocationError(RuntimeError):
    """Unsafe or incomplete artifact relocation."""


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()


def _canonical(path):
    path = Path(path)

    if (
        not path.is_absolute()
        or ".." in path.parts
        or path.resolve() != path
    ):
        raise RelocationError(
            f"Canonical absolute path required: {path}"
        )

    return path


def _validate_private_tree(root):
    uid = os.geteuid()
    device = root.lstat().st_dev

    for path in (root, *root.rglob("*")):

        info = path.lstat()

        if (
            info.st_uid != uid
            or info.st_dev != device
            or info.st_mode & 0o077
        ):
            raise RelocationError(
                f"Invalid private artifact: {path}"
            )

        if stat.S_ISDIR(info.st_mode):
            continue

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
        ):
            raise RelocationError(
                f"Invalid artifact type: {path}"
            )


class _Links(HTMLParser):

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and value:
                self.links.append(value)


def validate_product_links(products):
    """Check that local report links resolve within the products."""

    root = _canonical(products)

    checked = 0

    for page in sorted(root.rglob("*.html")):

        parser = _Links()
        parser.feed(page.read_text(encoding="utf-8"))

        for link in parser.links:

            parsed = urlsplit(link)

            if parsed.scheme in ("http", "https", "mailto", "data"):
                continue

            if parsed.scheme or parsed.netloc:
                raise RelocationError(
                    f"Unsupported report link: {link}"
                )

            if not parsed.path:
                continue

            relative = Path(unquote(parsed.path))

            if relative.is_absolute():
                raise RelocationError(
                    f"Absolute local report link: {link}"
                )

            target = (page.parent / relative).resolve()

            if (
                not target.is_relative_to(root)
                or not target.is_file()
            ):
                raise RelocationError(
                    f"Broken or escaping link: {page}: {link}"
                )

            checked += 1

    return checked


def _replacement_pattern(replacements):
    """Match complete directory references, not sibling prefixes."""

    alternatives = "|".join(
        re.escape(value)
        for value in sorted(
            replacements,
            key=len,
            reverse=True,
        )
    )

    return re.compile(
        r"(?<![\w./~%+-])"
        r"(?:" + alternatives + r")"
        r"(?=$|/|[\"'\s<>,;)\]}]|"
        r"&(?:quot|#x27|#39|gt|lt);)"
    )


def relocate_product_references(
    products,
    original_output,
    published_output,
):
    """Normalize references before manifest construction.

    Only references to the explicitly declared original product
    directory are translated.

    Historical input paths and executable provenance are preserved.

    Binary artifacts are not rewritten. Their hashes are recorded
    separately for comparison.

    This operation requires an unpublished private workspace.
    Failure invalidates the entire candidate generation.
    """

    root = _canonical(products)
    original = _canonical(original_output)
    published = _canonical(published_output)

    if original == published:
        raise RelocationError("Source and destination are identical")

    if (
        published.is_relative_to(original)
        or original.is_relative_to(published)
    ):
        raise RelocationError("Overlapping relocation paths")

    _validate_private_tree(root)

    receipt_path = root / RECEIPT

    if os.path.lexists(receipt_path):
        raise RelocationError("Relocation receipt already exists")

    old = str(original)
    new = str(published)

    replacements = {
        old: new,
        html.escape(old): html.escape(new),
        json.dumps(old)[1:-1]: json.dumps(new)[1:-1],
    }

    changed = {}
    unchanged = {}

    # Prepare all text transformations before modifying any files.
    updates = []

    for path in sorted(root.rglob("*")):

        if not path.is_file():
            continue

        relative = path.relative_to(root).as_posix()
        before = _digest(path)

        if path.suffix not in TEXT_SUFFIXES:
            unchanged[relative] = before
            continue

        source = path.read_text(encoding="utf-8")
        pattern = _replacement_pattern(replacements)

        revised = pattern.sub(
            lambda match: replacements[match.group(0)],
            source,
        )

        if pattern.search(revised):
            raise RelocationError(
                f"Unresolved output reference: {relative}"
            )

        if path.suffix == ".json":
            json.loads(revised)

        if revised != source:
            updates.append(
                (path, relative, before, revised)
            )
        else:
            unchanged[relative] = before

    for path, relative, before, revised in updates:

        path.write_text(revised, encoding="utf-8")

        changed[relative] = {
            "original_sha256": before,
            "relocated_sha256": _digest(path),
        }

    links = validate_product_links(root)

    receipt = {
        "schema_version": 1,
        "original_output": old,
        "published_output": new,
        "changed_text_artifacts": changed,
        "unchanged_artifacts": unchanged,
        "validated_local_links": links,
    }

    fd = os.open(
        receipt_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        )

    return receipt
