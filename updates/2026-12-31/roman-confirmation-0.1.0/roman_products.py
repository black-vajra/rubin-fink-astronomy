"""Select bounded Roman catalogue products."""

import re

MAX_CATALOGUE_BYTES = 32 * 1024 * 1024


def select_catalogue(coverage, products, budget=MAX_CATALOGUE_BYTES):
    if not isinstance(budget, int):
        raise ValueError("Budget must be an integer")

    if not 0 < budget <= MAX_CATALOGUE_BYTES:
        raise ValueError("Invalid acquisition budget")

    if coverage.get("footprint_status") != "INSIDE":
        return {"status": "COVERAGE_NOT_ESTABLISHED"}

    dataset = coverage.get("dataset", "")

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", dataset):
        raise ValueError("Invalid dataset identifier")

    filename = dataset + "_cat.parquet"

    candidates = [
        p for p in products
        if p.get("dataset") == dataset
        and p.get("filename") == filename
        and p.get("access") == "PUBLIC"
    ]

    if not candidates:
        return {"status": "NO_PUBLIC_CATALOGUE"}

    if len(candidates) != 1:
        return {"status": "AMBIGUOUS_PRODUCT_IDENTITY"}

    product = candidates[0]
    size = product.get("size")

    if type(size) is not int or size <= 0:
        return {"status": "INVALID_PRODUCT_SIZE"}

    if size > budget:
        return {
            "status": "OVER_BUDGET",
            "expected_bytes": size,
            "budget_bytes": budget
        }

    return {
        "status": "CATALOGUE_SELECTED",
        "dataset": dataset,
        "archive_id": coverage.get("archive_id"),
        "filter": coverage.get("filter"),
        "expected_bytes": size,
        "budget_bytes": budget,
        "product": product,
        "download_authorized": False
    }
