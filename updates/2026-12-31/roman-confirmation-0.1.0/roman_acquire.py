"""Explicitly authorized, bounded Roman catalogue acquisition."""

import hashlib
import json
import os
import re
import tempfile

from pathlib import Path

from roman_query import now
from roman_products import MAX_CATALOGUE_BYTES


PRODUCT_ENDPOINT = (
    "https://mast.stsci.edu/search/roman_wfi/"
    "api/v0.1/retrieve_product"
)


def acquire_catalogue(selection, parent, approved=False, get=None):
    if approved is not True:
        raise PermissionError("Explicit acquisition approval required")

    if selection.get("status") != "CATALOGUE_SELECTED":
        raise ValueError("No valid catalogue selection")

    product = selection["product"]
    dataset = selection["dataset"]
    filename = product["filename"]
    expected = selection["expected_bytes"]
    budget = selection["budget_bytes"]

    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", dataset)
        or filename != dataset + "_cat.parquet"
        or product.get("dataset") != dataset
        or product.get("access") != "PUBLIC"
        or product.get("size") != expected
        or type(expected) is not int
        or type(budget) is not int
        or not 0 < expected <= budget <= MAX_CATALOGUE_BYTES
    ):
        raise ValueError("Invalid product selection or budget")

    if get is None:
        import requests
        get = requests.get

    parent = Path(parent)
    parent.mkdir(parents=True, exist_ok=True)

    out = Path(tempfile.mkdtemp(
        prefix="roman-catalogue-", dir=parent
    ))

    part = out / (filename + ".part")

    receipt = {
        "mission": "roman_wfi",
        "provider": "MAST",
        "product": product,
        "archive_id": selection.get("archive_id"),
        "expected_bytes": expected,
        "budget_bytes": budget,
        "started_utc": now(),
        "status": "STARTED"
    }

    (out / "receipt.json").write_text(
        json.dumps(receipt, indent=2)
    )

    written = 0
    digest = hashlib.sha256()

    try:
        with get(
            PRODUCT_ENDPOINT,
            params={"product_name": filename},
            headers={"Accept-Encoding": "identity"},
            stream=True,
            timeout=(10, 30)
        ) as response:

            response.raise_for_status()

            if response.status_code != 200:
                raise ValueError("Unexpected HTTP status")

            length = response.headers.get("Content-Length")

            if length is not None and int(length) != expected:
                raise ValueError("Unexpected advertised file size")

            with part.open("xb") as stream:
                for chunk in response.iter_content(65536):
                    if written + len(chunk) > expected:
                        raise ValueError("Acquisition byte limit reached")

                    stream.write(chunk)
                    digest.update(chunk)
                    written += len(chunk)

                stream.flush()
                os.fsync(stream.fileno())

        if written != expected:
            raise ValueError("Acquired size differs from inventory")

        with part.open("rb") as stream:
            header = stream.read(4)
            stream.seek(-4, os.SEEK_END)
            footer = stream.read(4)

        if header != b"PAR1" or footer != b"PAR1":
            raise ValueError("Invalid Parquet format signature")

        part.replace(out / filename)

        receipt["status"] = "ACQUIRED"
        receipt["sha256"] = digest.hexdigest()

    except Exception as exc:
        receipt["status"] = "ACQUISITION_FAILED"
        receipt["error"] = str(exc)

    receipt["bytes_written"] = written
    receipt["completed_utc"] = now()

    temporary = out / "receipt.tmp"
    temporary.write_text(json.dumps(receipt, indent=2))
    temporary.replace(out / "receipt.json")

    return out, receipt
