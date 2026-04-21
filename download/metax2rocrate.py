#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 2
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

# TODO:
# Ensure all timestamps in Metax metadata are represented in ISO 8601 UTC Zulu format
# Add JSON-LD descriptions for all Fairdata reference values
# Review all Metax fields and values to ensure nothing is being missed

import sys
import socket
import copy
import urllib
import urllib.parse
import urllib3
import uuid
import rfc3986
from typing import Dict, Tuple, Any, Optional
from datetime import datetime, timezone
from download.fairdata import FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

if sys.version_info < (3, 9):
    raise ImportError("This implementation requires Python 3.9 or later.")

# This list of safe characters, for use by urlib.parse.quote() and related functions, permits structural URI characters
# and common filesystem punctuation that do not require escaping for interpretation of JSON-LD "@id" values as URIs, while
# forcing the encoding of spaces, double quotes, question marks, percent signs, etc. which must always be escaped:

SAFE_JSONLD_ID_CHARS = "/:#[]@!$&'()*+,;="


def url_escape_rocrate_id(id):
    """JSON-LD "@id" values must be valid URIs, so we need to ensure that any special characters in the
    raw ID are properly escaped. However, we want to allow common URI and filesystem characters to remain
    unescaped for readability, so we use a custom safe character set when encoding."""
    return urllib.parse.quote(id, SAFE_JSONLD_ID_CHARS)


def is_absolute_uri(uri: str) -> bool:
    try:
        uri_ref = rfc3986.uri_reference(uri)
        return bool(uri_ref.scheme)
    except Exception:
        return False


def generate_rocrate_id(id):
    """If the provided ID is not a URI, treat it as a local graph identifier."""
    if not is_absolute_uri(id):
        if not id.startswith('#'):
            id = f"#{id}"
    return url_escape_rocrate_id(id)


def generate_local_graph_id() -> str:
    """Return a dynamically generated token for use as a local graph identifier"""
    id = uuid.uuid4()
    return f"#{id}"


def get_pref_label(pref_label_obj: Dict[str, Any]) -> Optional[str]:
    if not pref_label_obj:
        return None
    if isinstance(pref_label_obj, dict):
        if "en" in pref_label_obj:
            return pref_label_obj["en"]
        for v in pref_label_obj.values():
            if isinstance(v, str) and v:
                return v
    return None


def get_first_key_value(obj: dict, keys: list) -> str | None:
    """Return the value of the first key which exists in the dict, else None"""
    if not obj:
        return None
    return next((obj[k] for k in keys if obj.get(k)), None)


def get_lang_string(obj: dict) -> str | None:
    """Returns the first language string which exists based on a prioritized list of options"""
    if not obj:
        return None
    return get_first_key_value(obj, [ "en", "fi", "sv", "und" ])


def get_iso_datetime(datetime_string: str) -> str:
    """Returns ISO 8601 UTC Zulu datetime based on specified datetime string
       Naive datetimes are interpreted as UTC."""
    # First try built-in datetime ISO parser
    try:
        dt = datetime.fromisoformat(datetime_string)
    except ValueError:
        # Fallback to dateutil if datetime parse fails
        try:
            from dateutil.parser import isoparse
            dt = isoparse(datetime_string)
        except Exception as exc:
            raise ValueError(f"Failed to parse datetime string: {datetime_string}") from exc
    # If naive timezone, assume UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    # Convert to UTC
    dt = dt.astimezone(timezone.utc)
    # Output in strict ISO-8601 Zulu form
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def convert_bytes_to_human_friendly_string(n_bytes: int) -> str:
    """
    Convert a number of bytes to a human-friendly string using binary prefixes
    (P, T, G, M, K). Always show one decimal place if needed.
    """
    suffixes = [
        (1024**5, 'P'),
        (1024**4, 'T'),
        (1024**3, 'G'),
        (1024**2, 'M'),
        (1024**1, 'K'),
    ]

    for factor, suffix in suffixes:
        if n_bytes >= factor:
            value = n_bytes / factor
            # Show no decimals if integer, else one decimal
            if value.is_integer():
                return f"{int(value)}{suffix}"
            else:
                return f"{value:.1f}{suffix}"

    return f"{n_bytes}B"  # smaller than 1K


def purge_none_values(obj):
    """Recursively remove (in place) all fields with value None, and all None values in lists"""
    if isinstance(obj, dict):
        for key in list(obj.keys()):
            value = obj[key]
            if value is None:
                del obj[key]
            else:
                purge_none_values(value)
    elif isinstance(obj, list):
        # Process each item in place
        for i, value in enumerate(obj):
            purge_none_values(value)


def purge_empty_values(obj, exempt_fields=[]):
    """
    Recursively removes None values, empty lists, and empty dictionaries.

    Args:
        obj: The object to purge (dict or list).
        exempt_fields: Optional list of keys to keep even if they are None/empty.
    """

    if isinstance(obj, dict):

        for key in list(obj.keys()):

            # Skip if the key is in the exempt list
            if key in exempt_fields:
                continue

            value = obj[key]

            # First clean children (tail recursive)
            purge_empty_values(value, exempt_fields)

            # Check if item should be deleted after cleaning children
            if value is None or value == [] or value == {}:
                del obj[key]

    elif isinstance(obj, list):

        # Iterate backwards to safely remove items without messing up the index
        for i in range(len(obj) - 1, -1, -1):

            value = obj[i]

            purge_empty_values(value, exempt_fields)

            if value is None or value == [] or value == {}:
                obj.pop(i)

    return obj


def convert_metax_to_rocrate(metax_dataset, metax_dataset_files) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Create an RO-Crate metadata description from the provided Metax dataset and file metadata.

    Args:
        metax_dataset (dict):       Metax v3 dataset metadata.
        metax_dataset_files (dict): Metax v3 file metadata.

    Returns:
        dict, dict: Tuple of RO-Crate object and dataset object as Python dictionaries.
    """

    rocrate = {
        "@context": [
            "https://w3id.org/ro/crate/1.1/context",
            {
                # These Schema.org properties are valid for use in the context of the resource types
                # defined in the RO-Crate JSON-LD, but the roc-validator does not allow any properties
                # which are not explicitly defined in the RO-Crate context, unless we add them explicitly
                # to the context here to keep the validator happy.
                "relatedLink": "https://schema.org/relatedLink",
                "sameAs": "https://schema.org/sameAs",
                "sha256": "https://schema.org/sha256",
                # We use the IANA "describedby" relation (same as used in FAIR Signposting) to map from 
                # the suomi.fi license URLs to their JSON-LD SPDX descriptions.
                "describedby": "http://www.w3.org/7/01/iana-registry/describedby",
                # The "wkt" property for defining the content location GeoShape is not included
                # in either the RO-Crate context nor Schema.org vocabulary, so we reference the
                # property definition in the OpenGIS ontology.
                "wkt": "http://www.opengis.net/ont/geosparql#asWKT"
            }
        ]
    }

    rocrate_dataset = {
        "@id": "./",
        "@type": "Dataset",
        "hasPart": []
    }

    rocrate_graph = [
        {
            "@id": "ro-crate-metadata.json",
            "@type": "CreativeWork",
            "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"},
            "about": {"@id": "./"},
            "license": { "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0" },
            "description": "RO-Crate Metadata File Descriptor (this file)",
            "dateCreated": datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        },
        rocrate_dataset
    ]

    # Identifier
    metax_dataset_id = metax_dataset["id"]
    dataset_identifier = metax_dataset.get("persistent_identifier", metax_dataset_id)
    rocrate_dataset["identifier"] = dataset_identifier

    # URL
    if dataset_identifier.startswith("doi:"):
        rocrate_dataset["url"] = f"https://doi.org/{dataset_identifier[4:]}"
    else:
        fqdn = socket.getfqdn()
        domain = '.'.join(fqdn.split('.')[1:]) if '.' in fqdn else fqdn
        rocrate_dataset["url"] = f"https://etsin.{domain}/dataset/{metax_dataset_id}"

    # Name
    rocrate_dataset["name"] = get_lang_string(metax_dataset.get("title"))

    # Description
    rocrate_dataset["description"] = get_lang_string(metax_dataset.get("description"))

    # Total size of dataset in human friendly representation
    total_files_size = int(metax_dataset.get("fileset", {}).get("total_files_size", 0))
    if total_files_size:
        rocrate_dataset["size"] = convert_bytes_to_human_friendly_string(total_files_size)

    # Access Rights
    access_rights = metax_dataset.get("access_rights", {})
    access_type = access_rights.get("access_type", {})
    access_rights_label = get_pref_label(access_type.get("pref_label"))
    access_rights_url = access_type.get("url")
    if access_rights_url:
        rocrate_dataset["conditionsOfAccess"] = { "@id": access_rights_url }
        if access_rights_label:
            rocrate_graph.append({
                "@id": access_rights_url,
                "@type": "DefinedTerm",
                "name": access_rights_label
            })

    # Licenses
    licenses = []
    added_to_graph = {}
    for license in metax_dataset.get("access_rights", {}).get("license", []):
        id = generate_rocrate_id(get_first_key_value(license, [ "custom_url", "url", "id" ]))
        # License (mapped to SPDX URL where possible, else as defined in Metax metadata)
        licenses.append({ "@id": id })
        if not added_to_graph.get(id): 
            value_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(id)
            if not value_description:
                value_description = {
                    "@type": "CreativeWork",
                    "description": get_lang_string(license.get("description")),
                    "name": get_lang_string(license.get("pref_label"))
                }
            value_description["@id"] = id
            rocrate_graph.append(value_description)
            added_to_graph[id] = True
    if len(licenses) == 0:
        id = "http://uri.suomi.fi/codelist/fairdata/license/code/notspecified"
        licenses.append({ "@id": id })
        if not added_to_graph.get(id): 
            value_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(id)
            if value_description:
                value_description["@id"] = id
                rocrate_graph.append(value_description)
                added_to_graph[id] = True
    rocrate_dataset["license"] = licenses[0] if licenses and len(licenses) == 1 else (licenses or None)

    # Add license descriptions for licenses used for dataset package resources explicitly, separately from dataset content
    for id in [ "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0",
                "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0" ]:
        if not added_to_graph.get(id): 
            value_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(id)
            if value_description:
                value_description["@id"] = id
                rocrate_graph.append(value_description)
                added_to_graph[id] = True
        if not added_to_graph.get("https://www.gnu.org/licenses/agpl-3.0.html"):
            rocrate_graph.append({
                "@id": "https://www.gnu.org/licenses/agpl-3.0.html",
                "@type": "CreativeWork",
                "describedby": "https://spdx.org/licenses/AGPL-3.0-only.jsonld",
                "url": "https://www.gnu.org/licenses/agpl-3.0.html"
            })
            added_to_graph["https://www.gnu.org/licenses/agpl-3.0.html"] = True

    # Published
    rocrate_dataset["datePublished"] = metax_dataset.get("issued")

    # Actors
    creators = []
    contributors = []
    publishers = []
    editors = []
    holders = []
    added_to_graph = {}
    for actor in metax_dataset.get("actors", []):
        person = actor.get("person")
        org = actor.get("organization")
        if person:
            id = generate_rocrate_id(get_first_key_value(person, [ "external_identifier", "id" ]))
            if org:
                orgid = generate_rocrate_id(get_first_key_value(org, [ "url", "id" ]))
                affiliation = { "@id": orgid }
            else:
                affiliation = None
            roles = actor["roles"]
            if "creator" in roles:
                creators.append({ "@id": id })
            if "contributor" in roles:
                contributors.append({ "@id": id })
            if "publisher" in roles:
                publishers.append({ "@id": id })
            if "curator" in roles:
                editors.append({ "@id": id })
            if "rights_holder" in roles:
                holders.append({ "@id": id })
            if not added_to_graph.get(id): 
                rocrate_graph.append({
                    "@id": id,
                    "@type": "Person",
                    "name": person.get("name"),
                    "affiliation": affiliation
                })
                added_to_graph[id] = True
            # TODO: Check if suomi.fi organization URI, and if so, get description from FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS
            if affiliation and not added_to_graph.get(orgid):
                org_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(orgid)
                if org_description:
                    org_description["@id"] = orgid
                    rocrate_graph.append(org_description)
                else:
                    rocrate_graph.append({
                        "@id": orgid,
                        "@type": "Organization",
                        "name": get_lang_string(org.get("pref_label"))
                    })
                added_to_graph[orgid] = True
    rocrate_dataset["creator"] = creators[0] if creators and len(creators) == 1 else (creators or None)
    rocrate_dataset["contributor"] = contributors[0] if contributors and len(contributors) == 1 else (contributors or None)
    rocrate_dataset["publisher"] = publishers[0] if publishers and len(publishers) == 1 else (publishers or None)
    rocrate_dataset["editor"] = editors[0] if editors and len(editors) == 1 else (editors or None)
    rocrate_dataset["copyrightHolder"] = holders[0] if holders and len(holders) == 1 else (holders or None)

    # Keywords
    rocrate_dataset["keywords"] = metax_dataset.get("keyword")

    # Field of Science
    audiences = []
    added_to_graph = {}
    for field in metax_dataset.get("field_of_science", []):
        id = generate_rocrate_id(get_first_key_value(field, [ "url", "id" ]))
        audiences.append({ "@id": id })
        if not added_to_graph.get(id): 
            rocrate_graph.append({
                "@id": id,
                "@type": "Audience",
                "description": get_lang_string(field.get("description")),
                "name": get_lang_string(field.get("pref_label"))
            })
    rocrate_dataset["audience"] = audiences[0] if audiences and len(audiences) == 1 else (audiences or None)

    # Themes
    themes = []
    added_to_graph = {}
    for theme in metax_dataset.get("theme", []):
        id = generate_rocrate_id(get_first_key_value(theme, [ "url", "id" ]))
        themes.append({ "@id": id })
        if not added_to_graph.get(id): 
            rocrate_graph.append({
                "@id": id,
                "@type": "DefinedTerm",
                "name": get_lang_string(theme.get("pref_label"))
            })
    rocrate_dataset["about"] = themes[0] if themes and len(themes) == 1 else (themes or None)

    # Spatial coverage
    locations = []
    added_to_graph = {}
    for spatial in metax_dataset.get("spatial", []):
        ref = spatial.get("reference", {})
        id = generate_rocrate_id(ref.get("url") or generate_local_graph_id())
        name = get_lang_string(ref.get("pref_label")) or spatial.get("geographic_name")
        address = spatial.get("full_address")
        geo = None
        geoid = None
        wkt = spatial.get("custom_wkt")
        if wkt:
           geoid = generate_local_graph_id()
           geo = {
               "@id": geoid,
               "@type": "GeoShape",
               "wkt": wkt
           }

        # Build the Place object
        place_entity = {
            "@id": id,
            "@type": "Place",
            "address": address,
            "name": name
        }

        # Only add the geo reference if we actually have a geo entity
        if geoid:
            place_entity["geo"] = { "@id": geoid }

        locations.append({ "@id": id })
        rocrate_graph.append(place_entity)

        if geo:
            rocrate_graph.append(geo)
    rocrate_dataset["contentLocation"] = locations[0] if locations and len(locations) == 1 else (locations or None)

    # Temporal coverage
    periods = []
    for temporal in metax_dataset.get("temporal", []):
        start = temporal.get("start_date")
        if start:
            end = temporal.get("end_date", "..")
            periods.append(f"{start}/{end}")
    rocrate_dataset["temporalCoverage"] = periods

    # NOTE: The following Metax dataset properties are ignored (at least for now):
    # data_catalog
    # language
    # infrastructure
    # other_identifiers
    # provenance
    # remote_resources
    # metadata_owner

    # Add files in metax_dataset_files to hasPart and graph
    for file in metax_dataset_files:
        pathname = file["pathname"].lstrip("/")
        id = url_escape_rocrate_id(f"dataset/{pathname}")
        ro_file = {
            "@id": id,
            "@type": "File",
            "sameAs": { "@id": url_escape_rocrate_id(f"{dataset_identifier}#{pathname}") },
            "contentSize": file["size"],
            "sha256": file["checksum"].replace("sha256:", "")
        }
        rocrate_dataset["hasPart"].append({ "@id": id })
        rocrate_graph.append(ro_file)

    # Attach graph to RO-Crate object
    rocrate["@graph"] = rocrate_graph

    purge_empty_values(rocrate)

    return rocrate, rocrate_dataset


def convert_package_rocrate_to_detached_rocrate(package_rocrate: dict) -> dict:
    """
    Create a detached RO-Crate from a package RO-Crate

    Args:
        package_rocrate (dict): Package RO-Crate

    Returns:
        dict: Detached RO-Crate object as a Python dictionary
    """

    detached_rocrate = copy.deepcopy(package_rocrate)

    detached_rocrate["@context"] = [
        "https://w3id.org/ro/crate/1.2/context",
        {
            "relatedLink": "https://schema.org/relatedLink",
            "sameAs": "https://schema.org/sameAs",
            "sha256": "https://schema.org/sha256",
            "describedby": "http://www.w3.org/7/01/iana-registry/describedby",
            "wkt": "http://www.opengis.net/ont/geosparql#asWKT"
        }
    ]

    file_map = {}

    for object in detached_rocrate["@graph"]:

        id = object["@id"]

        if id == "ro-crate-metadata.json":
            rocrate_metadata_object = object
        elif id == "./":
            dataset = object
            dataset_identifier = object["identifier"]
            new_dataset_id = generate_rocrate_id(dataset_identifier)
            object["@id"] = new_dataset_id
            object["mentions"] = { "@id": "ro-crate-metadata.json" }
        elif object["@type"] == "File":
            same_as = object.get("sameAs")
            if same_as:
                new_id = same_as["@id"]
                object["@id"] = new_id
                object["sameAs"] = None
                file_map[id] = new_id

    rocrate_metadata_object["about"]["@id"] = new_dataset_id
    rocrate_metadata_object["conformsTo"]["@id"] = "https://w3id.org/ro/crate/1.2"
    rocrate_metadata_object["description"] = "RO-Crate Metadata (Detached Dataset)"

    for part in dataset["hasPart"]:
        new_file_id = file_map.get(part["@id"])
        if new_file_id:
             part["@id"] = new_file_id

    purge_empty_values(detached_rocrate)

    return detached_rocrate
