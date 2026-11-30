#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 3
#
# Copyright (C) 2026 CSC - IT Center for Science Ltd.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License,
# or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public
# License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.
#
# @author CSC - IT Center for Science Ltd., Espoo Finland <servicedesk@csc.fi>
# @license GNU Affero General Public License, version 3
# @link https://www.csc.fi/
#--------------------------------------------------------------------------------

from __future__ import annotations

import json
import os
import sys
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker, ValidationError


def load_json(path: str, label: str) -> Any:
    if not path:
        print(f"Error: {label} environment variable is not set.", file=sys.stderr)
        sys.exit(2)
    if not os.path.isfile(path):
        print(f"Error: {label} file does not exist: {path}", file=sys.stderr)
        sys.exit(2)
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        print(
            f"Error: Invalid JSON in {label} ({path}) at line {exc.lineno}, col {exc.colno}: {exc.msg}",
            file=sys.stderr,
        )
        sys.exit(2)
    except OSError as exc:
        print(f"Error: Cannot read {label} ({path}): {exc}", file=sys.stderr)
        sys.exit(2)


def format_path(path_deque: Any) -> str:
    parts = list(path_deque)
    if not parts:
        return "$"
    out = "$"
    for part in parts:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += f"[{part!r}]"
    return out


def print_error(err: ValidationError, indent: str = "  ") -> None:
    inst_path = format_path(err.path)
    schema_path = "/".join(str(p) for p in err.schema_path)
    print(f"{indent}- At {inst_path}: {err.message}")
    print(f"{indent}  schema rule: {err.validator} @ {schema_path}")
    if err.context:
        for sub in sorted(err.context, key=lambda e: list(e.path)):
            print_error(sub, indent=indent + "  ")


def inspect_graph_contains(schema: dict[str, Any], instance: Any) -> None:
    """When @graph fails a 'contains' check, report per-item errors against $defs."""
    if not isinstance(instance, dict):
        return
    graph = instance.get("@graph")
    defs = schema.get("$defs")
    if not isinstance(graph, list) or not isinstance(defs, dict):
        return

    for def_name in sorted(defs):
        if not isinstance(defs[def_name], dict):
            continue
        subschema = {
            "$schema": schema.get("$schema", "https://json-schema.org/draft/2020-12/schema"),
            "$defs": defs,
            "$ref": f"#/$defs/{def_name}",
        }
        try:
            sub_validator = Draft202012Validator(subschema, format_checker=FormatChecker())
        except Exception:
            continue

        matching_indices: list[int] = []
        non_matching: list[tuple[int, Any, list[ValidationError]]] = []

        for idx, item in enumerate(graph):
            errs = list(sub_validator.iter_errors(item))
            if not errs:
                matching_indices.append(idx)
            else:
                non_matching.append((idx, item, errs))

        if not matching_indices and non_matching:
            print(f"\nDiagnostic for $defs/{def_name} (0 of {len(graph)} @graph items matched):")
            for idx, item, errs in non_matching:
                item_id = item.get("@id") if isinstance(item, dict) else None
                item_type = item.get("@type") if isinstance(item, dict) else None
                # Highlight candidate items (matching @id or @type) first, or list all
                label = f"@graph[{idx}]"
                if item_id is not None or item_type is not None:
                    label += f" (@id={item_id!r}, @type={item_type!r})"
                print(f"  {label}:")
                for err in sorted(errs, key=lambda e: list(e.path)):
                    print_error(err, indent="    ")


def main() -> int:
    schema_path = os.environ.get("JSON_SCHEMA", "").strip()
    example_path = os.environ.get("EXAMPLE_JSON", "").strip()

    schema = load_json(schema_path, "JSON_SCHEMA")
    instance = load_json(example_path, "EXAMPLE_JSON")

    try:
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
    except Exception as exc:
        print(f"Error: Invalid JSON Schema ({schema_path}): {exc}", file=sys.stderr)
        return 2

    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    if not errors:
        print("OK")
        return 0

    print(f"FAIL: {example_path} failed validation against {schema_path} ({len(errors)} top-level error(s)):")
    for err in errors:
        print_error(err, indent="  ")

    inspect_graph_contains(schema, instance)
    return 1


if __name__ == "__main__":
    sys.exit(main())

