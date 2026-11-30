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

import os
import sys

import pyshacl
from rdflib import Graph


def require_file_env(var_name: str) -> str:
    path = os.environ.get(var_name, "").strip()
    if not path:
        print(f"Error: {var_name} environment variable is not set.", file=sys.stderr)
        sys.exit(2)
    if not os.path.isfile(path):
        print(f"Error: {var_name} file does not exist: {path}", file=sys.stderr)
        sys.exit(2)
    return path


def load_graph(path: str, rdf_format: str, label: str) -> Graph:
    graph = Graph()
    try:
        graph.parse(path, format=rdf_format)
    except Exception as exc:
        print(
            f"Error: Failed to parse {label} ({path}) as {rdf_format}: {exc}",
            file=sys.stderr,
        )
        sys.exit(2)
    return graph


def main() -> int:
    example_path = require_file_env("EXAMPLE_JSON")
    shacl_path = require_file_env("SHACL_TTL")

    data_graph = load_graph(example_path, "json-ld", "EXAMPLE_JSON")
    shapes_graph = load_graph(shacl_path, "turtle", "SHACL_TTL")

    try:
        conforms, report_graph, report_text = pyshacl.validate(
            data_graph,
            shacl_graph=shapes_graph,
            ont_graph=None,
            inference="none",
            abort_on_first=False,
            allow_infos=True,
            allow_warnings=True,
            meta_shacl=False,
            advanced=True,
            js=False,
            debug=False,
        )
    except Exception as exc:
        print(f"Error: SHACL validation failed to execute: {exc}", file=sys.stderr)
        return 2

    _ = report_graph  # Available if programmatic inspection of report triples is needed.

    if conforms:
        print("OK")
        return 0

    print(f"FAIL: {example_path} does NOT conform to {shacl_path}")
    if report_text and report_text.strip():
        print(report_text.strip())
    return 1


if __name__ == "__main__":
    sys.exit(main())

