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
# Validate the file contents of an RO-Crate using the manifest details contained
# in the ro-crate-metadata.json and ro-crate-metadata.json.sha256 files.
#
# The RO-Crate is expected to be a valid RO-Crate which conforms to the Manifest
# RO-Crate Profile such that every file included in the RO-Crate content is
# specified to be of @type File and to have both a contentSize in bytes and
# sha256 checksum defined. C.f. https://download.fairdata.fi/profiles/Manifest
#
# Reports the following errors if detected:
#
# - MISSING: files listed in the manifest but not found in the RO-Crate content
# - FAIL:    mismatch between manifest details and file on disk
# - EXTRA:   files present in the RO-Crate content but not in the manifest
#
# This script is intended to be highly portable and should execute correctly in
# any environment which provides python version 3.9 or later.
#
# Execute the script within the root directory of the RO-Crate, e.g.:
#
#     cd <RO-Crate root directory>
#     python3 <path_to_script>/validate.py
#
# ----------------------------------------------------------------------------------

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote


def is_read_only_mount(target_dir: Path) -> bool:
    """Detect if target_dir resides on a read-only mount or non-writable share."""
    system = platform.system()
    resolved_str = str(target_dir.resolve())

    if system == "Darwin":
        if resolved_str == "/Volumes" or resolved_str.startswith("/Volumes/"):
            return True
        return not os.access(target_dir, os.W_OK)

    if system == "Linux":
        try:
            proc = subprocess.run(
                ["mountpoint", "-q", str(target_dir)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            is_mp = proc.returncode == 0
        except OSError:
            is_mp = False

        if is_mp:
            try:
                mounts_text = Path("/proc/mounts").read_text(encoding="utf-8")
                for line in mounts_text.splitlines():
                    parts = line.split()
                    if len(parts) >= 4 and parts[1] == resolved_str:
                        opts = parts[3].split(",")
                        if "ro" in opts:
                            return True
            except OSError:
                pass
            return False

        return not os.access(target_dir, os.W_OK)

    return not os.access(target_dir, os.W_OK)


def compute_file_checksum(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute and return the unadorned lowercase hex SHA-256 checksum hash of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def get_file_size(path: Path) -> int:
    """Return the byte size of a file, following any symlinks."""
    return path.stat().st_size


def parse_expected_size(raw_size: object) -> int | None:
    """Parse contentSize from a manifest entity into an integer byte count."""
    if isinstance(raw_size, bool):
        return None
    if isinstance(raw_size, int):
        return raw_size
    if isinstance(raw_size, str) and raw_size.strip().isdigit():
        return int(raw_size.strip())
    return None


def is_file_entity(entity: dict) -> bool:
    """Return True if a JSON-LD entity has @type 'File' (or contains 'File')."""
    entity_type = entity.get("@type")
    if isinstance(entity_type, str):
        return entity_type == "File"
    if isinstance(entity_type, list):
        return "File" in entity_type
    return False


def decode_crate_id(raw_id: str) -> str:
    """Convert a manifest @id string into a normalized relative path."""
    if not isinstance(raw_id, str) or not raw_id.strip():
        return ""
    decoded = unquote(raw_id).strip()
    # Strip control characters and normalize ./ prefix and slashes
    cleaned = "".join(ch for ch in decoded if ch >= " " and ch != "\x7f")
    cleaned = cleaned.replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/")


def load_checksum_from_file(checksum_file_path: Path) -> str:
    """Read a .sha256 file and return the checksum content."""
    content = checksum_file_path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Checksum file {checksum_file_path} is empty")
    return content.split()[0].lower()


def main() -> int:

    quick_check = os.environ.get("QUICK_CHECK") == "true"
    force_validation = os.environ.get("FORCE_VALIDATION") == "true"
    trust_manifest = os.environ.get("TRUST_MANIFEST") == "true"

    if quick_check:
        print(
            "\n*** Warning: Performing quick check using file sizes in place of checksums"
            "\n*** Full validation is NOT being performed!"
        )

    if trust_manifest:
        print(
            "\n*** Warning: The validity of ro-crate-metadata.json will NOT be verified against a checksum"
        )

    crate_dir = Path.cwd()

    if is_read_only_mount(crate_dir) and not force_validation:
        print("Validation does not need to be run on read-only mounted shares")
        return 1

    manifest_path = crate_dir / "ro-crate-metadata.json"

    print(f"\nPackage content:  {crate_dir}")
    print(f"Package manifest: {manifest_path}\n")

    if not trust_manifest:

        print("Validating the manifest ...")

        manifest_checksum_path = crate_dir / "ro-crate-metadata.json.sha256"

        if not manifest_path.is_file():
            print(f"Error: {manifest_path} does not exist", file=sys.stderr)
            return 1

        if not manifest_checksum_path.is_file():
            print(f"Error: {manifest_checksum_path} does not exist", file=sys.stderr)
            return 1

        try:
            expected_manifest_hash = load_checksum_from_file(manifest_checksum_path)
        except OSError as exc:
            print(f"Error reading manifest checksum file: {exc}", file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        try:
            actual_manifest_hash = compute_file_checksum(manifest_path)
        except OSError as exc:
            print(f"Error computing manifest file checksum: {exc}", file=sys.stderr)
            return 1

        if actual_manifest_hash != expected_manifest_hash:
            print("The package manifest file is corrupted! Aborting", file=sys.stderr)
            print(f"  Expected checksum: {expected_manifest_hash}", file=sys.stderr)
            print(f"  Actual checksum:   {actual_manifest_hash}", file=sys.stderr)
            return 1

    try:
        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error parsing {manifest_path}: {exc}", file=sys.stderr)
        return 1

    graph = manifest_data.get("@graph", [])

    if not isinstance(graph, list):
        print("Error: Manifest @graph is not a list", file=sys.stderr)
        return 1

    print("Validating all files listed in the manifest ...")

    manifest_files: dict[str, str] = {}
    total_files = 0
    missing_count = 0
    invalid_count = 0

    for entity in graph:

        if not isinstance(entity, dict) or not is_file_entity(entity):
            continue

        raw_id = entity.get("@id")
        rel_path = decode_crate_id(raw_id)

        # Ignore all RO-Crate special files
        if rel_path and rel_path.startswith("ro-crate-"):
            continue

        print(".", end="", flush=True)
        total_files += 1

        if not rel_path:
            print(f"\nMISSING: @id value '{raw_id}' could not be decoded to path")
            missing_count += 1
            continue
        
        expected_hash = entity.get("sha256")
        expected_hash_str = (
            expected_hash.strip().lower() if isinstance(expected_hash, str) else ""
        )

        manifest_files[rel_path] = expected_hash_str

        target = crate_dir / Path(rel_path)

        if not target.is_file():
            print(f"\nMISSING: {rel_path}")
            missing_count += 1
            continue

        if quick_check:
            expected_size = parse_expected_size(entity.get("contentSize"))
            actual_size = get_file_size(target)
            if expected_size is None or actual_size != expected_size:
                print(f"\nINVALID: {rel_path}")
                expected_display = (
                    f"{expected_size} bytes"
                    if expected_size is not None
                    else "<missing or invalid in manifest>"
                )
                print(f"  Expected size: {expected_display}")
                print(f"  Actual size:   {actual_size} bytes")
                invalid_count += 1
        else:
            if not expected_hash_str:
                print(f"\nINVALID: {rel_path}")
                print("  Checksum missing from manifest")
                invalid_count += 1
                continue

            actual_hash = compute_file_checksum(target)

            if actual_hash != expected_hash_str:
                print(f"\nINVALID: {rel_path}")
                print(f"  Expected checksum: {expected_hash_str}")
                print(f"  Actual checksum:   {actual_hash}")
                invalid_count += 1

    print("\nChecking for files not listed in manifest ...")

    unexpected_count = 0
    disk_files: list[str] = []

    for root, dirs, files in os.walk(crate_dir, followlinks=False):
        # Prune symlinked directories so we don't traverse into external targets
        dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink()]
        for name in files:
            full_path = Path(root) / name
            # Skip symlinks that resolve to directories
            if full_path.is_symlink() and full_path.is_dir():
                continue
            rel = full_path.relative_to(crate_dir).as_posix()
            disk_files.append(rel)

    for rel in sorted(disk_files):
        # Ignore all RO-Crate special files
        if rel.startswith('ro-crate-'):
            continue
        print(".", end="", flush=True)
        if rel not in manifest_files:
            print(f"\nUNEXPECTED: {rel}")
            unexpected_count += 1

    errors = missing_count + invalid_count + unexpected_count

    print()
    print(f"Total files validated:  {total_files}")
    print(f"Total invalid files:    {invalid_count}")
    print(f"Total missing files:    {missing_count}")
    print(f"Total unexpected files: {unexpected_count}")
    print()

    if errors > 0:
        print("WARNING: The RO-Crate is INVALID according to the manifest details")
        print(f"Errors detected: {errors}")
        return 1

    print("The RO-Crate is VALID according to the manifest details")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())