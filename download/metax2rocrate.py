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

import sys

if sys.version_info < (3, 9):
    raise ImportError("This implementation requires Python 3.9 or later.")

import socket
import urllib
import urllib.parse
import urllib3
import uuid
import rfc3986
import copy
from datetime import datetime, timezone
from download.fairdata import FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# All Fairdata RO-Crate profiles are aligned by the same version
FAIRDATA_PROFILE_VERSION = "1.0"


# This list of safe characters, for use by urlib.parse.quote() and related functions, permits structural URI characters
# and common filesystem punctuation that do not require escaping for interpretation of JSON-LD "@id" values as URIs, while
# forcing the encoding of spaces, double quotes, question marks, percent signs, etc. which must always be escaped:

SAFE_JSONLD_ID_CHARS = "/:[]@!$&'()*+,;="


def url_escape_rocrate_id(id: str):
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


def generate_rocrate_id(id: str):
    """If the provided ID is not a URI, treat it as a local graph identifier"""
    if not id:
        return None
    if is_absolute_uri(id):
        return url_escape_rocrate_id(id)
    id = url_escape_rocrate_id(id)
    if not id.startswith('#'):
        id = f"#{id}"
    return id


def generate_local_graph_id() -> str:
    """Return a dynamically generated token for use as a local graph identifier"""
    id = uuid.uuid4()
    return f"#{id}"


def get_first_key_value(obj: dict, keys: list) -> str | None:
    """Return the value of the first key which exists in the dict, else None"""
    if not obj:
        return None
    return next((obj[k] for k in keys if obj.get(k)), None)


def get_lang_string(obj: dict) -> str | None:
    """Returns the first language string which exists based on a prioritized list of options, falling back on the first defined value"""
    if not obj:
        return None
    lang_string = get_first_key_value(obj, ["en", "fi", "sv", "und"])
    if not lang_string:
        lang_string = next(iter(obj.values()), None)
    return lang_string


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


def normalize_timestamp(timestamp: str = None) -> str | None:
    """
    Normalizes a date/datetime string:
    - Date-only input (e.g. "YYYY-MM-DD") returns "YYYY-MM-DD"
    - Datetime input returns "YYYY-MM-DDThh:mm:ssZ"
    Returns None if the input is empty or None
    """
    if not timestamp or not isinstance(timestamp, str) or not timestamp.strip():
        return None

    timestamp = timestamp.strip()
    ts_to_parse = timestamp.replace("Z", "+00:00")

    has_time = False

    try:
        dt = datetime.fromisoformat(ts_to_parse)
        # Python 3.11+ parses date-only strings with fromisoformat.
        # Check if a time component was explicitly included in the input.
        if "T" in timestamp or " " in timestamp:
            has_time = True
    except ValueError:
        # Fallback for Python < 3.11 or alternate formats
        try:
            dt = datetime.strptime(timestamp, "%Y-%m-%d")
            has_time = False
        except ValueError:
            raise ValueError(f"Unrecognized or invalid datetime format: '{timestamp}'")

    # If time component exists, convert to UTC if timezone info is present
    if has_time:
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Date-only output
    return dt.strftime("%Y-%m-%d")


def purge_empty_values(obj: dict | list, exempt_fields: list[str] | None = None):
    """
    Recursively removes None values, empty lists, and empty dictionaries.

    Args:
        obj (dict | list):     The object to purge
        exempt_fields (list):  Optional list of keys to keep even if they are None/empty.
    """

    if exempt_fields is None:
        exempt_fields = []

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


def collapse_singleton_lists(obj: dict | list, target_fields: list[str] | None = None):
    """
    Recursively replaces singleton lists with their single member, 
    but ONLY for dictionary keys explicitly listed in target_fields.

    Args:
        obj (dict | list): The object/document to process
        target_fields (list): List of keys that are allowed to be collapsed from a list to a scalar.
    """
    if target_fields is None:
        target_fields = ["seeAlso", "url", "describedby"]

    if isinstance(obj, dict):
        for key in list(obj.keys()):
            value = obj[key]
            
            # Recurse first (post-order traversal)
            collapse_singleton_lists(value, target_fields)

            # ONLY collapse if the key is explicitly in our target allowlist
            if key in target_fields:
                while isinstance(obj[key], list) and len(obj[key]) == 1:
                    obj[key] = obj[key][0]

    elif isinstance(obj, list):
        # Process all items inside the list recursively
        for i in range(len(obj)):
            collapse_singleton_lists(obj[i], target_fields)

    return obj


def convert_metax_to_detached_rocrate(metax_dataset: dict, metax_dataset_files: list[dict], domain: str = None) -> dict:
    """
    Create a detached RO-Crate metadata description from the provided Metax dataset and file metadata

    Args:
        metax_dataset (dict):             Metax v3 dataset metadata
        metax_dataset_files (list[dict]): Metax v3 file metadata
        domain:                           Domain to use in Etsin URLs, defaulting to server domain

    Returns:
        dict: Detached RO-Crate metadata as a Python dictionary
    """

    if not domain:
        fqdn = socket.getfqdn()
        domain = '.'.join(fqdn.split('.')[1:]) if '.' in fqdn else fqdn

    # Keep track of reference descriptions added to graph as needed so there is only one copy ever added to the graph
    added_to_graph = {}

    # Identifier
    metax_dataset_id = metax_dataset["id"]
    dataset_identifier = metax_dataset.get("persistent_identifier", f"https://metax.{domain}/v3/datasets/{metax_dataset_id}")

    rocrate = {
        "@context": [
            "https://w3id.org/ro/crate/1.2/context",
            {
                # We use the W3C Powder property "describedby", which is the official linked data property
                # for the IANA "describedby" relation (same as used in FAIR Signposting), to map from  the
                # suomi.fi license URLs to their JSON-LD SPDX descriptions.
                "describedby": {
                    "@id": "https://www.w3.org/2007/05/powder-s#describedby",
                    "@type": "@id"
                },
                # The "wkt" property for defining the content location GeoShape is not included
                # in either the RO-Crate context nor Schema.org vocabulary, so we reference the
                # property definition in the OpenGIS ontology.
                "wkt": {
                    "@id": "http://www.opengis.net/ont/geosparql#asWKT",
                    "@type": "http://www.w3.org/2001/XMLSchema#string"
                }
            }
        ]
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    rocrate_dataset = {
        "@id": dataset_identifier,
        "@type": "Dataset",
        # The identifier property value isn't redundant with the @id value as it has different semantics
        # and purpose from the graph node @id, so both are required in order to satisfy all use cases and
        # it also provides consistent interpretation by JSON only (non-JSON-LD) agents.
        "identifier": dataset_identifier,
        "hasPart": []
    }

    rocrate_metadata_json = {
        "@id": "ro-crate-metadata.json",
        "@type": "CreativeWork",
        "description": "RO-Crate Metadata File Descriptor (Detached Dataset)",
        "dateCreated": timestamp,
        "name": f"{metax_dataset_id}-ro-crate-metadata.json",
        "conformsTo": [
            { "@id": "https://w3id.org/ro/crate/1.2" },
            { "@id": f"https://download.fairdata.fi/profiles/FairdataDataset/{FAIRDATA_PROFILE_VERSION}" }
        ],
        "about": { "@id": dataset_identifier },
        "author": { "@id": "https://ror.org/04m8m1253" },          # CSC
        "copyrightHolder": { "@id": "https://ror.org/04m8m1253" }, # CSC
        "license": { "@id": "https://creativecommons.org/publicdomain/zero/1.0/" }
    }

    rocrate_graph = [
        rocrate_metadata_json,
        rocrate_dataset,
        {
            "@id": f"https://download.fairdata.fi/profiles/FairdataDataset/{FAIRDATA_PROFILE_VERSION}",
            "@type": "Profile",
            "name": f"Fairdata Dataset RO-Crate Profile (v{FAIRDATA_PROFILE_VERSION})",
            "description": "Profile defining a Fairdata Dataset (detached dataset) Research Object Crate",
            "describedby": f"https://download.fairdata.fi/profiles/FairdataDataset/{FAIRDATA_PROFILE_VERSION}/ro-crate-metadata.json"
        }
    ]

    # URL
    if dataset_identifier.startswith("doi:"):
        dataset_url = f"https://doi.org/{dataset_identifier[4:]}"
    elif dataset_identifier.startswith("urn:nbn:fi:"):
        dataset_url = f"https://urn.fi/{dataset_identifier}"
    else:
        dataset_url = f"https://etsin.{domain}/dataset/{metax_dataset_id}"
    rocrate_dataset["url"] = dataset_url

    # Name
    rocrate_dataset["name"] = get_lang_string(metax_dataset.get("title")) or metax_dataset_id

    # Description
    rocrate_dataset["description"] = get_lang_string(metax_dataset.get("description")) or f"Dataset {metax_dataset_id}"

    # Data Catalog
    data_catalog = metax_dataset["data_catalog"]
    rocrate_dataset["includedInDataCatalog"] = {"@id": data_catalog}
    rocrate_graph.append({
        "@id": data_catalog,
        "@type": "DataCatalog"
    })

    # Total size of dataset in bytes
    total_files_size = int(metax_dataset.get("fileset", {}).get("total_files_size", 0))
    if total_files_size:
        rocrate_dataset["size"] = str(total_files_size)

    # Access Rights and Restriction Grounds
    access_rights = metax_dataset.get("access_rights", {})
    access_type = access_rights.get("access_type", {})
    access_rights_label = get_lang_string(access_type.get("pref_label"))
    access_rights_url = access_type.get("url")
    rocrate_dataset["conditionsOfAccess"] = access_rights_label or access_rights_url or None

    usage_info = []
    for grounds in access_rights.get("restriction_grounds", []):
        grounds_url = grounds.get("url")
        grounds_label = get_lang_string(grounds.get("pref_label"))
        if grounds_url:
            if not added_to_graph.get(grounds_url):
                usage_info.append({"@id": grounds_url})
                rocrate_graph.append({
                    "@id": grounds_url,
                    "@type": "CreativeWork",
                    "description": grounds_label
                })
                added_to_graph[grounds_url] = True
    rocrate_dataset["usageInfo"] = usage_info[0] if usage_info and len(usage_info) == 1 else (usage_info or None)

    # Licenses
    licenses = []
    for license in access_rights.get("license") or [
            {
                "url": "http://uri.suomi.fi/codelist/fairdata/license/code/notspecified",
                "in_scheme": "http://uri.suomi.fi/codelist/fairdata/license",
                "pref_label": {
                    "en": "License Not Specified",
                    "fi": "Ei määritelty"
                }
            }]:
        id = generate_rocrate_id(get_first_key_value(license, [ "custom_url", "url", "id" ]))
        value_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(id)
        if value_description:
            value_description = copy.deepcopy(value_description)
            identifier = value_description.get("identifier")
            if identifier:
                id = identifier
        else:
            value_description = {
                "@type": "CreativeWork",
                "description": get_lang_string(license.get("description")),
                "name": get_lang_string(license.get("pref_label"))
            }
        licenses.append({ "@id": id })
        if not added_to_graph.get(id): 
            value_description["@id"] = id
            rocrate_graph.append(value_description)
            added_to_graph[id] = True
    rocrate_dataset["license"] = licenses[0] if licenses and len(licenses) == 1 else (licenses or None)

    # Add license descriptions for licenses used for dataset package resources explicitly, separately from dataset content
    for id in [ "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0",
                "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0" ]:
        value_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(id)
        if value_description:
            value_description = copy.deepcopy(value_description)
            identifier = value_description.get("identifier")
            if identifier:
                id = identifier
            if not added_to_graph.get(id): 
                value_description["@id"] = id
                rocrate_graph.append(value_description)
                added_to_graph[id] = True

    # Published
    published = normalize_timestamp(
        metax_dataset.get("issued")
        or metax_dataset.get("created")
        or metax_dataset.get("record_created")
    )
    if published:
        rocrate_dataset["datePublished"] = published[:10]
    else:
        raise Exception ("Metax metadata defines no suitable publication timestamp")

    # Created (earliest defined relevant timestamp)
    keys = [
        "created",
        "record_created"
    ]
    normalized_dates = [
        normalized
        for key in keys
        if (normalized := normalize_timestamp(metax_dataset.get(key))) is not None
    ]
    rocrate_dataset["dateCreated"] = min(normalized_dates) if normalized_dates else None

    # Modified (latest defined relevant timestamp)
    keys = [
        "last_cumulative_addition",
        "record_modified",
        "modified",
        "issued",
        "created",
        "record_created"
    ]
    normalized_dates = [
        normalized
        for key in keys
        if (normalized := normalize_timestamp(metax_dataset.get(key))) is not None
    ]
    rocrate_dataset["dateModified"] = max(normalized_dates) if normalized_dates else None

    # Language
    languages = []
    for language in metax_dataset.get("language", []):
        id = generate_rocrate_id(get_first_key_value(language, [ "url", "id" ]))
        if not added_to_graph.get(id): 
            rocrate_graph.append({
                "@id": id,
                "@type": "Language",
                "name": get_lang_string(language.get("pref_label"))
            })
            added_to_graph[id] = True
        languages.append({ "@id": id })
    rocrate_dataset["inLanguage"] = languages[0] if languages and len(languages) == 1 else (languages or None)

    # Actors
    creators = []
    contributors = []
    publishers = []
    editors = []
    holders = []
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
            # Check if suomi.fi organization URI, and if so, get description from FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS
            if affiliation:
                org_description = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(orgid)
                if org_description:
                    org_description = copy.deepcopy(org_description)
                    # Use ROR identifier if defined and equate to Metax suomi.fi URI
                    identifier = org_description.get("identifier")
                    if identifier:
                        orgid = identifier
                        affiliation = { "@id": orgid }
                    if not added_to_graph.get(orgid):
                        org_description["@id"] = orgid
                        rocrate_graph.append(org_description)
                        added_to_graph[orgid] = True
                else:
                    if not added_to_graph.get(orgid):
                        rocrate_graph.append({
                            "@id": orgid,
                            "@type": "Organization",
                            "name": get_lang_string(org.get("pref_label"))
                        })
                        added_to_graph[orgid] = True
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
    rocrate_dataset["author"] = creators[0] if creators and len(creators) == 1 else (creators or None)
    rocrate_dataset["contributor"] = contributors[0] if contributors and len(contributors) == 1 else (contributors or None)
    rocrate_dataset["publisher"] = publishers[0] if publishers and len(publishers) == 1 else (publishers or None)
    rocrate_dataset["editor"] = editors[0] if editors and len(editors) == 1 else (editors or None)
    rocrate_dataset["copyrightHolder"] = holders[0] if holders and len(holders) == 1 else (holders or None)

    # Keywords
    rocrate_dataset["keywords"] = metax_dataset.get("keyword")

    # Field of Science
    audiences = []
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
            added_to_graph[id] = True
    rocrate_dataset["audience"] = audiences[0] if audiences and len(audiences) == 1 else (audiences or None)

    # Themes
    themes = []
    for theme in metax_dataset.get("theme", []):
        id = generate_rocrate_id(get_first_key_value(theme, [ "url", "id" ]))
        themes.append({ "@id": id })
        if not added_to_graph.get(id): 
            rocrate_graph.append({
                "@id": id,
                "@type": "DefinedTerm",
                "name": get_lang_string(theme.get("pref_label"))
            })
            added_to_graph[id] = True
    rocrate_dataset["about"] = themes[0] if themes and len(themes) == 1 else (themes or None)

    # Spatial Coverage
    locations = []
    for spatial in metax_dataset.get("spatial", []):
        ref = spatial.get("reference", {})
        url = ref.get("url")
        if url:
            id = generate_rocrate_id(url)
        else:
            id = generate_local_graph_id()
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

        # Ensure no duplicates, which can occur in some datasets
        if not added_to_graph.get(id):
            locations.append({ "@id": id })
            rocrate_graph.append(place_entity)
            added_to_graph[id] = True

        if geo:
            rocrate_graph.append(geo)
    rocrate_dataset["contentLocation"] = locations[0] if locations and len(locations) == 1 else (locations or None)

    # Temporal Coverage
    periods = []
    for temporal in metax_dataset.get("temporal", []):
        start = temporal.get("start_date")
        if start:
            end = temporal.get("end_date", "..")
            periods.append(f"{start}/{end}")
    rocrate_dataset["temporalCoverage"] = periods

    # NOTE: The following Metax dataset properties are ignored (at least for now):
    #
    # funding
    # provenance
    # relation
    # infrastructure
    # other_identifiers
    # metadata_owner
    # remote_resources
    # bibliographic_citation
    # created
    # modified
    # (all internal service-specific technical properties)

    # Add CSC organization details if not already in graph
    ror = "https://ror.org/04m8m1253"
    if not added_to_graph.get(ror):
        orgid = "http://uri.suomi.fi/codelist/fairdata/organization/code/09206320"
        org_description = copy.deepcopy(FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(orgid))
        org_description["@id"] = ror
        rocrate_graph.append(org_description)
        added_to_graph[ror] = True

    # Add files, if any, in metax_dataset_files to hasPart and graph
    if len(metax_dataset_files) > 0:
        conformsTo = rocrate_metadata_json.get("conformsTo", [])
        conformsTo.append({ "@id": f"https://download.fairdata.fi/profiles/Manifest/{FAIRDATA_PROFILE_VERSION}" })
        rocrate_metadata_json["conformsTo"] = conformsTo
        rocrate_graph.append({
            "@id": f"https://download.fairdata.fi/profiles/Manifest/{FAIRDATA_PROFILE_VERSION}",
            "@type": "Profile",
            "name": f"Manifest RO-Crate Profile (v{FAIRDATA_PROFILE_VERSION})",
            "description": "Profile defining a Manifest Research Object Crate",
            "describedby": f"https://download.fairdata.fi/profiles/Manifest/{FAIRDATA_PROFILE_VERSION}/ro-crate-metadata.json"
        })
        for file in metax_dataset_files:
            pathname = file["pathname"].lstrip("/")
            id = f"{dataset_identifier}#{url_escape_rocrate_id(pathname)}"
            checksum_uri = file.get("checksum") or ""
            prefix, sep, checksum = checksum_uri.partition(":")
            if not sep or not prefix or prefix != "sha256":
                checksum = None
            size = file.get("size")
            if size is not None:
                size = str(size)
            ro_file = {
                "@id": id,
                "@type": "File",
                "identifier": id,
                "name": pathname,
                "contentSize": size,
                "sha256": checksum
            }
            rocrate_dataset["hasPart"].append({ "@id": id })
            rocrate_graph.append(ro_file)

    # Attach graph to RO-Crate object
    rocrate["@graph"] = rocrate_graph

    purge_empty_values(rocrate)
    collapse_singleton_lists(rocrate)

    return rocrate
 

def sanitize_files_from_detached_rocrate(detached_rocrate: dict) -> dict:
    """
    Sanitize all file metadata from a detached RO-Crate (used for restricted datasets where file metadata should not be shown)

    Args:
        detached_rocrate (dict): Detached RO-Crate

    Returns:
        dict: The sanitized detached RO-Crate object as a Python dictionary
    """

    sanitized_rocrate = copy.deepcopy(detached_rocrate)
    graph = sanitized_rocrate["@graph"]
    new_graph = []

    for object in graph:

        object_id = object["@id"]
        object_type = object["@type"]

        if object_id.endswith("ro-crate-metadata.json"):
            if object.get("about", {}).get("@id") == "./":
                raise Exception("RO-Crate dataset is not a detached dataset")
            new_graph.append(object)
        elif object_type == "Dataset":
            if object_id == "./":
                raise Exception("RO-Crate dataset is not a detached dataset")
            object["hasPart"] = [ { "@id": "#restricted_dataset_files" } ]
            new_graph.append(object)
            new_graph.append({
                "@id": "#restricted_dataset_files",
                "@type": "CreativeWork",
                "name": "Restricted Dataset Files",
                "description": "The metadata describing the files which are part of the published dataset content are not included in this detached dataset RO-Crate, and file details and content are available only to authorized users."
            })
        elif object_type != "File":
            new_graph.append(object)

    sanitized_rocrate["@graph"] = new_graph

    return sanitized_rocrate

