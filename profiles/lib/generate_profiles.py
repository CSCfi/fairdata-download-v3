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

import re
import shutil
import zipfile
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from markdown_it import MarkdownIt
from markupsafe import Markup, escape
from rocratepcc import *

#--------------------------------------------------------------------------------

VERSION = "1.0"

#--------------------------------------------------------------------------------

PROFILE_TYPE_URI = "http://www.w3.org/ns/dx/prof/Profile"
MANIFEST_PROFILE_URI = f"https://download.fairdata.fi/profiles/Manifest/{VERSION}"

_BLOCK_PRESERVE_RE = re.compile(
    r"(<(?:pre|textarea)\b[^>]*>.*?</(?:pre|textarea)>)",
    re.DOTALL | re.IGNORECASE,
)


def run_validate_py(crate_dir: Path) -> None:
    result = subprocess.run(
        ["python3", "validate.py"],
        cwd=crate_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    output = f"{result.stdout}{result.stderr}"

    if result.returncode != 0 or "The RO-Crate is VALID according to the manifest details" not in output:
        raise RuntimeError(
            f"Validation failed for {crate_dir} (exit code {result.returncode})\n{output}"
        )


def add_conforms_to(node: dict, profile_iri: str) -> None:
    target = {"@id": profile_iri}
    existing = node.get("conformsTo")

    if existing is None:
        node["conformsTo"] = target
    elif isinstance(existing, list):
        if target not in existing:
            existing.append(target)
    else:
        if existing != target:
            node["conformsTo"] = [existing, target]


def get_file_size_and_checksum(path: Path) -> tuple[str, str]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while chunk := f.read(65536):
            size += len(chunk)
            h.update(chunk)
    return str(size), h.hexdigest()


def write_manifest_crate(output_dir: Path, crate_json_str: str,) -> None:

    data = json.loads(crate_json_str)

    for node in data.get("@graph", []):
        node_type = node.get("@type")
        is_file = node_type == "File" or (isinstance(node_type, list) and "File" in node_type)
        file_id = node.get("@id", "")

        # ro-crate-metadata.json cannot contain its own post-write sha256;
        # validate.py skips ro-crate-metadata.json.sha256 in the file loop.

        if file_id == "ro-crate-metadata.json":
            add_conforms_to(node, MANIFEST_PROFILE_URI)

        if is_file and file_id and file_id != "ro-crate-metadata.json":
            target = output_dir / file_id
            if not target.is_file():
                raise FileNotFoundError(f"Manifest file missing before checksum calculation: {target}")
            size_str, digest = get_file_size_and_checksum(target)
            node["contentSize"] = size_str
            node["sha256"] = digest

    metadata_path = output_dir / "ro-crate-metadata.json"
    metadata_path.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")

    _, metadata_digest = get_file_size_and_checksum(metadata_path)
    sha256_path = output_dir / "ro-crate-metadata.json.sha256"
    sha256_path.write_text(f"{metadata_digest}\n", encoding="utf-8")


def zip_profile_dir(source_dir: Path, zip_path: Path, archive_root: str) -> None:
    root_path = Path(archive_root)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in source_dir.rglob("*"):
            if file_path.is_file():
                rel_path = file_path.relative_to(source_dir)
                zf.write(file_path, arcname=str(root_path / rel_path))


def build_md_renderer() -> MarkdownIt:
    md = MarkdownIt("commonmark")
    md.enable("table")
    return md


def indent_block(html_fragment: str, spaces: int = 4) -> str:
    """Indent non-code block lines of an HTML fragment by `spaces` spaces."""
    pad = " " * spaces
    parts = _BLOCK_PRESERVE_RE.split(html_fragment)
    out: list[str] = []

    for idx, part in enumerate(parts):
        if not part:
            continue
        if idx % 2 == 1:
            out.append(part)
            continue

        indented_lines = [
            f"{pad}{line}" if line.strip() else ""
            for line in part.splitlines()
        ]
        out.append("\n".join(indented_lines))

    return "\n".join(out)


def write_preview_html(
    md: MarkdownIt,
    md_path: Path,
    output_dir: Path,
    title: str,
    profile: str,
    include_links: bool = True,
) -> Path:
    md_text = md_path.read_text(encoding="utf-8")
    raw_body_html = md.render(md_text)
    indented_body_html = Markup(indent_block(raw_body_html, spaces=8))

    ts = datetime.now(timezone.utc)
    timestamp_str = escape(ts.strftime("%Y-%m-%dT%H:%M:%SZ"))

    safe_title = escape(title)
    safe_profile_type = escape(PROFILE_TYPE_URI)

    if include_links:
        link_items = [
            Markup(
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="example.json" type="application/ld+json">Example</a>\n'
                '        </p>'
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="ro-crate-metadata.json" type="application/ld+json">Profile RO-Crate Metadata (JSON-LD)</a>\n'
                '        </p>'
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="schema.json" type="application/schema+json">Profile JSON Schema <span style="color: red; font-size: 0.6em; vertical-align: text-top;">[experimental]</span></a>\n'
                '        </p>'
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="shacl.ttl" type="text/turtle">Profile SHACL <span style="color: red; font-size: 0.6em; vertical-align: text-top;">[experimental]</span></a>\n'
                '        </p>'
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="validate.py" type="text/plain">Example Manifest Validation Script (Python)</a>\n'
                '        </p>'
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="validate.sh" type="text/plain">Example Manifest Validation Script (Bash)</a>\n'
                '        </p>'
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="validate.ps1" type="text/plain">Example Manifest Validation Script (Powershell)</a>\n'
                '        </p>'
            )
        ]
        if profile == "FairdataDatasetDistribution":
            link_items.append(Markup(
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="flatten-ro-crate.py" type="text/plain">Example RO-Crate Flattening Script (Python)</a>\n'
                '        </p>'
            ))
        if profile in [ "FairdataDatasetDistribution", "DatasetDistribution" ]:
            link_items.append(Markup(
                '        <p class="ro-crate-metadata-link">\n'
                '            <a href="README.html" type="text/plain">Example \'Easy Open\' README.html redirection file (HTML)</a>\n'
                '        </p>'
            ))
        link_items.append(Markup(
            '        <p class="ro-crate-metadata-link">\n'
            '            <a href="../{profile}-{version}.zip" type="application/zip">Download (ZIP)</a>\n'
            "        </p>"
        ).format(profile=profile, version=VERSION))
        links = Markup("").join(link_items)
    else:
        links = ""

    footer_html = Markup(
        '    <footer style="text-align: center;">\n'
        "        <p>Generated: {timestamp}</p>\n"
        "    </footer>"
    ).format(
        timestamp=timestamp_str,
        version=VERSION,
    )

    doc_html = Markup(
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '    <meta charset="utf-8">\n'
        '    <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "    <title>{title} (v{version})</title>\n"
        '    <meta name="dc.type" content="{profile_type}">\n'
        '    <link rel="describedby" type="application/ld+json" href="ro-crate-metadata.json" title="Profile RO-Crate Metadata (JSON-LD)">\n'
        '    <link rel="canonical" href="https://download.fairdata.fi/profiles/{profile}/{version}">\n'
        '    <style>\n'
        '        body {{\n'
        '            padding: 50px 200px 50px 200px;\n'
        '            font-family: Arial, Helvetica, sans-serif;\n'
        '            font-weight: 100;\n'
        '            font-style: normal;\n'
        '            font-size: 1em;\n'
        '            line-height: 1.5;\n'
        '        }}\n'
        '        code {{\n'
        '            color: #6b6b6b;\n'
        '            font-size: 1.15em;\n'
        '            font-weight: 200;\n'
        '        }}\n'
        '        a {{\n'
        '            color: #0076a3;\n'
        '            text-decoration: none;\n'
        '        }}\n'
        '        a:hover {{\n'
        '            text-decoration: underline;\n'
        '        }}\n'
        '        strong {{\n'
        '            font-weight: 700;\n'
        '        }}\n'
        '        .ro-crate-metadata-link {{\n'
        '            font-size: 1.2em;\n'
        '        }}\n'
        '    </style>\n'
        "</head>\n"
        "<body>\n"
        '    <header style="text-align: left; padding-bottom: 20px">\n'
        "        <p>Version:&nbsp;{version}&nbsp;—&nbsp;Canonical&nbsp;URI:&nbsp;&nbsp;<code>https://download.fairdata.fi/profiles/{profile}/{version}</code></p>\n"
        "    </header>\n"
        '    <main typeof="{profile_type}">\n'
        "{body}\n"
        "        <hr>\n"
        "{links}\n"
        "    </main>\n"
        "{footer}\n"
        "</body>\n"
        "</html>\n"
    ).format(
        title=safe_title,
        profile_type=safe_profile_type,
        links=links,
        body=indented_body_html,
        footer=footer_html,
        profile=profile,
        version=VERSION,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    index_path = output_dir / "ro-crate-preview.html"
    index_path.write_text(str(doc_html), encoding="utf-8")
    return index_path


script_dir = Path(__file__).resolve().parent.parent
md_renderer = build_md_renderer()

types = [
    UsedType(iri = "https://schema.org/CreativeWork", name = "CreativeWork"),
    UsedType(iri = "https://schema.org/File", name = "File"),
    UsedType(iri = PROFILE_TYPE_URI, name = "Profile"),
]

authors = [
    Author(orcid = "0009-0008-9425-4840", name = "Patrick Stickler")
]

id = "./"
license = License(iri = "https://www.gnu.org/licenses/agpl-3.0.html", name = "GNU Affero General Public License v3.0 or later")

#---

title = "Manifest RO-Crate Profile"

print(f"Generating {title}")

specifications = [
    TextualResource(
        name = f"Manifest RO-Crate Profile Specification v{VERSION}",
        file_path = "ro-crate-preview.html",
        encoding_format = "text/html",
        root_data_entity_id = id
    )
]

examples = [
    TextualResource(
        name = f"Manifest RO-Crate Profile Example v{VERSION}",
        file_path = "example.json",
        encoding_format = "application/ld+json",
        root_data_entity_id = id
    )
]

constraints = [
    TextualResource(
        name = f"Manifest RO-Crate Profile SHACL v{VERSION}",
        file_path = "shacl.ttl",
        encoding_format = "text/turtle",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Manifest RO-Crate Profile JSON Schema v{VERSION}",
        file_path = "schema.json",
        encoding_format = "application/schema+json",
        root_data_entity_id = id
    )
]

utilities = [
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Python)",
        file_path = "validate.py",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Bash)",
        file_path = "validate.sh",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Powershell)",
        file_path = "validate.ps1",
        encoding_format = "text/plain",
        root_data_entity_id = id
    )
]

resourceDescriptors = [
    Specification(specifications),
    Example(examples),
    Constraint(constraints),
    Specification(utilities)
]

rootEntity = RootDataEntity(
        id = id,
        name = title,
        description = "Profile defining an attached Research Object Crate with Manifest",
        version = VERSION,
        license = license,
        used_types = types,
        resource_descriptors = resourceDescriptors,
        authors = authors
    )

profile = Profile(
        rootEntity,
        license = license
    )

profile_name = "Manifest"
output_root_dir = script_dir / "www" / profile_name
output_dir = output_root_dir / VERSION
output_dir.mkdir(parents=True, exist_ok=True)
md_source = script_dir / f"{profile_name}.md"

write_preview_html(md_renderer, md_source, output_dir, title, profile_name)

shutil.copy2(script_dir / f"{profile_name}.example.json", output_dir / "example.json")
shutil.copy2(script_dir / f"{profile_name}.shacl.ttl", output_dir / "shacl.ttl")
shutil.copy2(script_dir / f"{profile_name}.schema.json", output_dir / "schema.json")
shutil.copy2(script_dir / "static" / "utilities" / "validate.py", output_dir / "validate.py")
shutil.copy2(script_dir / "static" / "utilities" / "validate.sh", output_dir / "validate.sh")
shutil.copy2(script_dir / "static" / "utilities" / "validate.ps1", output_dir / "validate.ps1")

write_manifest_crate(output_dir, profile.ToROCrateJsonString(spaces=4))

run_validate_py(output_dir)

zip_basename = f"{profile_name}-{VERSION}"
zip_filename = f"{zip_basename}.zip"
zip_profile_dir(Path(output_dir), Path(output_root_dir / zip_filename), zip_basename)

#---

title = "Fairdata Dataset RO-Crate Profile"
print(f"Generating {title}")

specifications = [
    TextualResource(
        name = f"Fairdata Dataset RO-Crate Profile Specification v{VERSION}",
        file_path = "ro-crate-preview.html",
        encoding_format = "text/html",
        root_data_entity_id = id
    )
]

examples = [
    TextualResource(
        name = f"Fairdata Dataset RO-Crate Profile Example v{VERSION}",
        file_path = "example.json",
        encoding_format = "application/ld+json",
        root_data_entity_id = id
    )
]

constraints = [
    TextualResource(
        name = f"Fairdata Dataset RO-Crate Profile SHACL v{VERSION}",
        file_path = "shacl.ttl",
        encoding_format = "text/turtle",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Fairdata Dataset RO-Crate Profile JSON Schema v{VERSION}",
        file_path = "schema.json",
        encoding_format = "application/schema+json",
        root_data_entity_id = id
    )
]

utilities = [
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Python)",
        file_path = "validate.py",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Bash)",
        file_path = "validate.sh",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Powershell)",
        file_path = "validate.ps1",
        encoding_format = "text/plain",
        root_data_entity_id = id
    )
]

resourceDescriptors = [
    Specification(specifications),
    Example(examples),
    Constraint(constraints),
    Specification(utilities)
]

rootEntity = RootDataEntity(
        id = id,
        name = title,
        description = "Profile defining a Fairdata Dataset (detached dataset) Research Object Crate",
        version = VERSION,
        license = license,
        used_types = types,
        resource_descriptors = resourceDescriptors,
        authors = authors
    )

profile = Profile(
        rootEntity,
        license = license
    )

profile_name = "FairdataDataset"
output_root_dir = script_dir / "www" / profile_name
output_dir = output_root_dir / VERSION
output_dir.mkdir(parents=True, exist_ok=True)
md_source = script_dir / f"{profile_name}.md"

write_preview_html(md_renderer, md_source, output_dir, title, profile_name)

shutil.copy2(script_dir / f"{profile_name}.example.json", output_dir / "example.json")
shutil.copy2(script_dir / f"{profile_name}.shacl.ttl", output_dir / "shacl.ttl")
shutil.copy2(script_dir / f"{profile_name}.schema.json", output_dir / "schema.json")
shutil.copy2(script_dir / "static" / "utilities" / "validate.py", output_dir / "validate.py")
shutil.copy2(script_dir / "static" / "utilities" / "validate.sh", output_dir / "validate.sh")
shutil.copy2(script_dir / "static" / "utilities" / "validate.ps1", output_dir / "validate.ps1")

write_manifest_crate(output_dir, profile.ToROCrateJsonString(spaces=4))

run_validate_py(output_dir)

zip_basename = f"{profile_name}-{VERSION}"
zip_filename = f"{zip_basename}.zip"
zip_profile_dir(Path(output_dir), Path(output_root_dir / zip_filename), zip_basename)

#---

title = "Fairdata Dataset Distribution RO-Crate Profile"

print(f"Generating {title}")

specifications = [
    TextualResource(
        name = f"Fairdata Dataset Distribution RO-Crate Profile Specification v{VERSION}",
        file_path = "ro-crate-preview.html",
        encoding_format = "text/html",
        root_data_entity_id = id
    )
]

examples = [
    TextualResource(
        name = f"Fairdata Dataset Distribution RO-Crate Profile Example v{VERSION}",
        file_path = "example.json",
        encoding_format = "application/ld+json",
        root_data_entity_id = id
    )
]

constraints = [
    TextualResource(
        name = f"Fairdata Dataset Distribution RO-Crate Profile SHACL v{VERSION}",
        file_path = "shacl.ttl",
        encoding_format = "text/turtle",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Fairdata Dataset Distribution RO-Crate Profile JSON Schema v{VERSION}",
        file_path = "schema.json",
        encoding_format = "application/schema+json",
        root_data_entity_id = id
    )
]

utilities = [
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Python)",
        file_path = "validate.py",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Bash)",
        file_path = "validate.sh",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Powershell)",
        file_path = "validate.ps1",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example FairdataDatasetDistribution RO-Crate Flattening Script v{VERSION} (Python)",
        file_path = "flatten-ro-crate.py",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example 'Easy Open' README.html redirection file (HTML)",
        file_path = "README.html",
        encoding_format = "text/html",
        root_data_entity_id = id
    )
]

resourceDescriptors = [
    Specification(specifications),
    Example(examples),
    Constraint(constraints),
    Specification(utilities)
]

rootEntity = RootDataEntity(
        id = id,
        name = title,
        description = "Profile defining a Fairdata Dataset Distribution (attached dataset) Research Object Crate",
        version = VERSION,
        license = license,
        used_types = types,
        resource_descriptors = resourceDescriptors,
        authors = authors
    )

profile = Profile(
        rootEntity,
        license = license
    )

profile_name = "FairdataDatasetDistribution"
output_root_dir = script_dir / "www" / profile_name
output_dir = output_root_dir / VERSION
output_dir.mkdir(parents=True, exist_ok=True)
md_source = script_dir / f"{profile_name}.md"

write_preview_html(md_renderer, md_source, output_dir, title, profile_name)

shutil.copy2(script_dir / f"{profile_name}.example.json", output_dir / "example.json")
shutil.copy2(script_dir / f"{profile_name}.shacl.ttl", output_dir / "shacl.ttl")
shutil.copy2(script_dir / f"{profile_name}.schema.json", output_dir / "schema.json")
shutil.copy2(script_dir / "static" / "utilities" / "validate.py", output_dir / "validate.py")
shutil.copy2(script_dir / "static" / "utilities" / "validate.sh", output_dir / "validate.sh")
shutil.copy2(script_dir / "static" / "utilities" / "validate.ps1", output_dir / "validate.ps1")
shutil.copy2(script_dir / "static" / "utilities" / "flatten-ro-crate.py", output_dir / "flatten-ro-crate.py")
shutil.copy2(script_dir / "static" / "README.html", output_dir / "README.html")

write_manifest_crate(output_dir, profile.ToROCrateJsonString(spaces=4))

run_validate_py(output_dir)

zip_basename = f"{profile_name}-{VERSION}"
zip_filename = f"{zip_basename}.zip"
zip_profile_dir(Path(output_dir), Path(output_root_dir / zip_filename), zip_basename)

#---

title = "Dataset Distribution RO-Crate Profile"

print(f"Generating {title}")

specifications = [
    TextualResource(
        name = f"Dataset Distribution RO-Crate Profile Specification v{VERSION}",
        file_path = "ro-crate-preview.html",
        encoding_format = "text/html",
        root_data_entity_id = id
    )
]

examples = [
    TextualResource(
        name = f"Dataset Distribution RO-Crate Profile Example v{VERSION}",
        file_path = "example.json",
        encoding_format = "application/ld+json",
        root_data_entity_id = id
    )
]

constraints = [
    TextualResource(
        name = f"Dataset Distribution RO-Crate Profile SHACL v{VERSION}",
        file_path = "shacl.ttl",
        encoding_format = "text/turtle",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Dataset Distribution RO-Crate Profile JSON Schema v{VERSION}",
        file_path = "schema.json",
        encoding_format = "application/schema+json",
        root_data_entity_id = id
    )
]

utilities = [
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Python)",
        file_path = "validate.py",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Bash)",
        file_path = "validate.sh",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example Manifest Validation Script v{VERSION} (Powershell)",
        file_path = "validate.ps1",
        encoding_format = "text/plain",
        root_data_entity_id = id
    ),
    TextualResource(
        name = f"Example 'Easy Open' README.html redirection file (HTML)",
        file_path = "README.html",
        encoding_format = "text/html",
        root_data_entity_id = id
    )
]

resourceDescriptors = [
    Specification(specifications),
    Example(examples),
    Constraint(constraints),
    Specification(utilities)
]

rootEntity = RootDataEntity(
        id = id,
        name = title,
        description = "Profile defining a Dataset Distribution (attached dataset) Research Object Crate",
        version = VERSION,
        license = license,
        used_types = types,
        resource_descriptors = resourceDescriptors,
        authors = authors
    )

profile = Profile(
        rootEntity,
        license = license
    )

profile_name = "DatasetDistribution"
output_root_dir = script_dir / "www" / profile_name
output_dir = output_root_dir / VERSION
output_dir.mkdir(parents=True, exist_ok=True)
md_source = script_dir / f"{profile_name}.md"

write_preview_html(md_renderer, md_source, output_dir, title, profile_name)

shutil.copy2(script_dir / f"{profile_name}.example.json", output_dir / "example.json")
shutil.copy2(script_dir / f"{profile_name}.shacl.ttl", output_dir / "shacl.ttl")
shutil.copy2(script_dir / f"{profile_name}.schema.json", output_dir / "schema.json")
shutil.copy2(script_dir / "static" / "utilities" / "validate.py", output_dir / "validate.py")
shutil.copy2(script_dir / "static" / "utilities" / "validate.sh", output_dir / "validate.sh")
shutil.copy2(script_dir / "static" / "utilities" / "validate.ps1", output_dir / "validate.ps1")
shutil.copy2(script_dir / "static" / "README.html", output_dir / "README.html")

write_manifest_crate(output_dir, profile.ToROCrateJsonString(spaces=4))

run_validate_py(output_dir)

zip_basename = f"{profile_name}-{VERSION}"
zip_filename = f"{zip_basename}.zip"
zip_profile_dir(Path(output_dir), Path(output_root_dir / zip_filename), zip_basename)
