#!/usr/bin/env python3
# ----------------------------------------------------------------------------------
# Copyright (C) 2026 CSC - IT Center for Science Ltd.
#
# This program is free software: you can redistribute it and/or modify it under the
# terms of the GNU Affero General Public License as published by the Free Software
# Foundation, either version 3 of the License, or (at your option) any later version.
# See https://www.gnu.org/licenses/agpl-3.0.html
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public
# License for more details.
#
# @author CSC - IT Center for Science Ltd., Espoo Finland <servicedesk@csc.fi>
# @license GNU Affero General Public License, version 3
# @link https://www.csc.fi/
# ----------------------------------------------------------------------------------
#
# Flattens a Fairdata Download Service attached dataset package conforming to the
# FairdataDatasetDistribution profile, in place, into a simplified, traditional
# single-root attached RO-Crate containing only the originally published dataset
# content, and the minimal ro-crate-metadata.json and ro-crate-preview.html files.
#
# This is for ingestion into third-party repositories/services which expect a plain,
# single-root attached RO-Crate and cannot correctly extract and ingest only the
# mainEntity Dataset within the FairdataDatasetDistribution RO-Crate, corresponding
# to the originally published dataset.
#
# What this script does:
#
#   - Removes the root-level resource files and directories README.html,
#     ro-crate-metadata.json.sha256, utilities/ and their metadata details
#     from the ro-crate-metadata.json file.
#
#   - Retains ro-crate-preview.html, since its dataset-description content is
#     equally valid for the detached, attached and flattened forms of the
#     RO-Crate, but strips out its final "Dataset Package Organization" /
#     "Dataset Package Validation" section (corresponding to the HTML
#     <div id="dataset_package_documentation"> element), which only applies
#     to the two-level package structure being removed. 
#
#   - Updates ro-crate-metadata.json to discard the package-level root Dataset
#     entity ("./") and all non-official RO-Crate files included in the root of
#     the dataset package (README.html, utilities/*, ro-crate-metadata.json.sha256,
#     and ro-crate-preview.html), along with any contextual entities which are left
#     unreferenced as a result.
#
#   - Promotes the "dataset/" part (and its RO-Crate metadata) to become the
#     new crate root ("./"), both in the filesystem and ro-crate-metadata.json,
#     so a naive/generic RO-Crate consumer reads the correct creator, license,
#     name and datePublished directly off the root without needing to understand
#     "mainEntity" indirection.
#
#   - Leaves every other file's contentSize/sha256 values untouched (same
#     bytes, just promoted paths), so the result stays checksum-compatible
#     with the manifest details contained in ro-crate-metadata.json.
#
# WARNING: this transformation is DESTRUCTIVE. ONLY run it against a disposable
# copy of the dataset package.
#
# This script is intended to be highly portable and compatible with any Python3
# environment, using only the core libraries.
#
# Execute the script within the root directory of the RO-Crate, e.g.:
#
#     cd <RO-Crate root directory>
#     python3 <path_to_script>/flatten-ro-crate.py
#
#--------------------------------------------------------------------------------

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

FAIRDATA_PROFILE_PREFIX = "https://download.fairdata.fi/profiles/"
DIV_OPEN_RE = re.compile(r"<div\b", re.IGNORECASE)
DIV_CLOSE_RE = re.compile(r"</div>", re.IGNORECASE)
TARGET_DIV_RE = re.compile(r'<div[^>]*\bid=["\']dataset_package_documentation["\']', re.IGNORECASE)


def remove_path(target: Path) -> None:
    if not target.exists() and not target.is_symlink():
        return
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)


def strip_dataset_package_documentation(html_text: str) -> tuple[str, bool, bool]:
    """
    Strip <div id="dataset_package_documentation">...</div> tracking nested <div> depth.
    Returns (new_html, found_target, removed_target).
    """
    found = False
    removed = False
    depth = 0
    skipping = False
    out_lines: list[str] = []

    for line in html_text.splitlines(keepends=True):
        if not skipping and TARGET_DIV_RE.search(line):
            found = True
            opens = len(DIV_OPEN_RE.findall(line))
            closes = len(DIV_CLOSE_RE.findall(line))
            depth = opens - closes
            if depth > 0:
                skipping = True
            else:
                removed = True
            continue

        if skipping:
            opens = len(DIV_OPEN_RE.findall(line))
            closes = len(DIV_CLOSE_RE.findall(line))
            depth += opens - closes
            if depth <= 0:
                skipping = False
                removed = True
            continue

        out_lines.append(line)

    return "".join(out_lines), found, removed


def collect_referenced_ids(node: object, out: set[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "@id" and isinstance(value, str):
                out.add(value)
            else:
                collect_referenced_ids(value, out)
    elif isinstance(node, list):
        for item in node:
            collect_referenced_ids(item, out)


def unprefix_dataset_id(value: str) -> str:
    return re.sub(r"^dataset/", "", value, count=1)


def transform_metadata(data: dict, remove_ids: set[str]) -> dict:

    graph = data.get("@graph", [])

    kept = [
        entity
        for entity in graph
        if isinstance(entity, dict) and entity.get("@id") not in remove_ids
    ]

    renamed: list[dict] = []

    for entity in kept:

        item = json.loads(json.dumps(entity))
        entity_id = item.get("@id")
        entity_type = item.get("@type")

        if entity_id == "dataset/":
            item["@id"] = "./"
        elif entity_type == "File" and isinstance(entity_id, str) and entity_id.startswith("dataset/"):
            item["@id"] = unprefix_dataset_id(entity_id)
        elif entity_id == "ro-crate-metadata.json":
            item.pop("mainEntity", None)

        conforms_to = item.get("conformsTo")

        if isinstance(conforms_to, list):
            item["conformsTo"] = [
                entry
                for entry in conforms_to
                if not (
                    isinstance(entry, dict)
                    and isinstance(entry.get("@id"), str)
                    and entry["@id"].startswith(FAIRDATA_PROFILE_PREFIX)
                )
            ]

        renamed.append(item)

    for item in renamed:
        if item.get("@id") == "./" and item.get("@type") == "Dataset":
            has_part = item.get("hasPart")
            if isinstance(has_part, list):
                for part in has_part:
                    if isinstance(part, dict) and isinstance(part.get("@id"), str):
                        part["@id"] = unprefix_dataset_id(part["@id"])

    referenced: set[str] = set()

    for item in renamed:
        without_id = {k: v for k, v in item.items() if k != "@id"}
        collect_referenced_ids(without_id, referenced)

    pruned = [
        item
        for item in renamed
        if (
            item.get("@type") == "File"
            or item.get("@id") == "./"
            or item.get("@id") == "ro-crate-metadata.json"
            or item.get("@id") in referenced
        )
    ]

    result: dict = {}

    if "@context" in data:
        result["@context"] = data["@context"]

    result["@graph"] = pruned

    return result


def main() -> int:

    script_name = Path(sys.argv[0]).name

    if len(sys.argv) < 2 or sys.argv[1] != "-y":

        print()
        print("WARNING!")
        print()
        print("This script will DESTRUCTIVELY modify the FairdataDatasetDistribution RO-Crate in this")
        print("directory to produce a minimal attached dataset RO-Crate containing only the originally")
        print("published dataset content, suitable for clean ingestion into a dataset repository.")
        print()
        print("The files README.html and ro-crate-metadata.json.sha256*, and the entire subdirectory")
        print("utilities/ will be permanently deleted and the remaining ro-crate-* files sanitized")
        print("accordingly.")
        print()
        print("The ro-crate-preview.html file will be kept, with the dataset package organization")
        print("section stripped out, and with its file details omitted from ro-crate-metadata.json.")
        print()
        print("The ro-crate-metadata.json file will be updated to include only details about the")
        print("originally published dataset and its files.")
        print()
        print("The contents of the dataset/ part and its RO-Crate metadata will be promoted to become")
        print('the new RO-Crate root ("./"), both in the filesystem and ro-crate-metadata.json.')
        print()
        print("It is the responsibility of the individual executing this script to ensure that the")
        print("resultant RO-Crate is valid, true to the originally published dataset, and suitable")
        print("for use and/or publication.")
        print()

        try:
            reply = input("Continue? [y/N] ").strip()
        except EOFError:
            reply = ""
        if reply not in {"y", "Y", "yes", "YES", "Yes"}:
            print("Aborted.")
            return 1

    cwd = Path.cwd()

    metadata_path = cwd / "ro-crate-metadata.json"

    if not metadata_path.is_file():
        print(f"{script_name}: Error: ro-crate-metadata.json not found in {cwd}", file=sys.stderr)
        print("Run this script from the root of a Fairdata Download Service dataset package.", file=sys.stderr)
        return 1

    dataset_dir = cwd / "dataset"

    if not dataset_dir.is_dir():
        print(f"{script_name}: Error: dataset/ subdirectory not found in {cwd}", file=sys.stderr)
        return 1

    try:
        metadata_data = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"{script_name}: Error: failed to read/parse ro-crate-metadata.json: {exc}", file=sys.stderr)
        return 1

    graph = metadata_data.get("@graph", [])

    has_root_dataset = isinstance(graph, list) and any(
        isinstance(entity, dict)
        and entity.get("@id") == "./"
        and entity.get("@type") == "Dataset"
        for entity in graph
    )

    if not has_root_dataset:
        print(
            f'{script_name}: Error: ro-crate-metadata.json does not look like an attached dataset package RO-Crate (no root "./" Dataset entity)',
            file=sys.stderr,
        )
        return 1

    #--------------------------------------------------------------------------------
    # Remove auxiliary package resources
    #--------------------------------------------------------------------------------

    package_resources = [
        "README.html",
        "ro-crate-metadata.json.sha256",
        "ro-crate-metadata.json.sha256.asc",
        "utilities"
    ]

    for resource in package_resources:
        print(f"Removing {resource} ...")
        try:
            remove_path(cwd / resource)
        except:
            pass

    #--------------------------------------------------------------------------------
    # Transform ro-crate-preview.html
    #
    # Strip the dataset-package-structure section out of ro-crate-preview.html
    # (if present), since its dataset-description content otherwise applies
    # equally well to the flattened crate. It is kept on disk but omitted
    # entirely from the metadata graph below (per RO-Crate 1.2's own convention
    # for "RO-Crate Website" files), so no checksum/size tracking is needed here.
    # Nested <div>s (e.g. the package diagram) inside the target element are
    # handled by tracking open/close depth rather than matching the first
    # "</div>" found.
    #--------------------------------------------------------------------------------

    print("Transforming ro-crate-preview.html ...")

    preview_path = cwd / "ro-crate-preview.html"

    if preview_path.is_file():
        original_html = preview_path.read_text(encoding="utf-8")
        transformed_html, found_target, removed_target = strip_dataset_package_documentation(original_html)
        if not found_target:
            print(
                f"{script_name}: Warning: no dataset_package_documentation element found in ro-crate-preview.html; leaving it unchanged",
                file=sys.stderr,
            )
        elif not removed_target or "dataset_package_documentation" in transformed_html:
            print(
                f"{script_name}: Warning: could not remove dataset_package_documentation element in ro-crate-preview.html; leaving it unchanged",
                file=sys.stderr,
            )
        else:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=cwd, delete=False
            ) as tmp_preview:
                tmp_preview.write(transformed_html)
                tmp_preview_name = tmp_preview.name
            os.replace(tmp_preview_name, preview_path)

    print("Transforming ro-crate-metadata.json ...")

    package_resources.extend(
        [
            "README.html",
            "ro-crate-preview.html",
            "ro-crate-metadata.json.sha256",
            "ro-crate-metadata.json.sha256.asc",
            "utilities/validate.py",
            "utilities/validate.sh",
            "utilities/validate.ps1",
            "utilities/flatten-ro-crate.py"
        ]
    )

    remove_ids = set(package_resources) | {"./"}

    transformed_metadata = transform_metadata(metadata_data, remove_ids)
    serialized_metadata = json.dumps(transformed_metadata, indent=4, ensure_ascii=False) + "\n"

    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=cwd, delete=False
    ) as tmp_meta:
        tmp_meta.write(serialized_metadata)
        tmp_meta_name = tmp_meta.name

    os.replace(tmp_meta_name, metadata_path)

    print("Promoting dataset/* to root ...")

    for entry in os.listdir(dataset_dir):
        src = dataset_dir / entry
        dst = cwd / entry
        if dst.exists() or dst.is_symlink():
            if dst.is_symlink() or dst.is_file():
                dst.unlink()
            elif dst.is_dir():
                shutil.rmtree(dst)
        shutil.move(str(src), str(dst))

    dataset_dir.rmdir()

    print("Done")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
