"""Publish complete, validated cumulative scientific generations."""

import re
from private_product_copy import copy_private_products

from pathlib import Path

from cumulative_validation import (
    REQUIRED_FILES,
    validate_cumulative_generation,
)

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)

from generation_selection import (
    read_latest,
    select_generation,
)

from product_relocation import relocate_product_references


def publish_cumulative_products(
    storage,
    generation,
    products,
    *,
    provenance,
    expected_current,
):
    """Publish and explicitly select finalized scientific products.

    Products must reside in a trusted, caller-owned private
    workspace. No backend may continue modifying them.

    Publication and selection are separate durable operations.
    Selection failure may leave a complete, unselected generation.

    An existing generation is never overwritten.
    """

    if (
        not isinstance(generation, str)
        or re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}",
            generation,
        ) is None
        or generation == "LATEST.json"
    ):
        raise ValueError("Invalid generation identifier")

    products = Path(products)

    if (
        not products.is_absolute()
        or products.resolve() != products
        or not products.is_dir()
    ):
        raise ValueError("Canonical product directory required")

    published = storage.root / generation

    def builder(stage):

        copy_private_products(
            products,
            stage,
            shared_gid=storage.shared_gid,
        )

        relocate_product_references(
            stage,
            products,
            published,
        )

    output = publish_verified_generation(
        storage,
        generation,
        builder,
        required_files=REQUIRED_FILES,
        provenance=provenance,
        validator=validate_cumulative_generation,
    )

    manifest = verify_generation(
        output,
        required_files=REQUIRED_FILES,
    )

    pointer = select_generation(
        storage,
        generation,
        required_files=REQUIRED_FILES,
        expected_current=expected_current,
    )

    return output, manifest, pointer


def selected_cumulative_report(storage):
    """Resolve the authoritative report, never the newest filename."""

    pointer = read_latest(
        storage,
        required_files=REQUIRED_FILES,
    )

    if pointer is None:
        return None

    directory = storage.root / pointer["generation"]

    return directory / "report.json"
