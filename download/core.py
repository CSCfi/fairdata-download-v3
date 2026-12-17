#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 3
#
# Copyright (C) 2025 CSC - IT Center for Science Ltd.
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

if sys.version_info < (3, 12):
    raise ImportError("This implementation requires Python 3.12 or later.")

import os
import re
import string
import random
import copy
import hmac
import hashlib
import time
import urllib
import json
import subprocess
import pwd
import grp
import errno
import stat
import uuid
import shutil
import urllib3
import pathlib
import requests
import logging
from typing import Any
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from datetime import datetime, timezone
from json_canonical import canonicalize
from xml.etree import ElementTree as ET
from rocrate.rocrate import ROCrate
from rocrate_validator import services, models
from download.fairdata import FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS
from download.metax2rocrate import convert_metax_to_detached_rocrate, convert_bytes_to_human_friendly_string, \
                                   url_escape_rocrate_id, purge_empty_values, collapse_singleton_lists, \
                                   sanitize_files_from_detached_rocrate

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Enforce UTF-8 default encoding for Python IO
os.environ["PYTHONUTF8"] = "1"
sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
sys.stderr.reconfigure(encoding='utf-8', line_buffering=True)

# Configure ResourceSync XML generator
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
RS_NS = "http://www.openarchives.org/rs/terms/"
ET.register_namespace("", SITEMAP_NS)
ET.register_namespace("rs", RS_NS)


# === Setup basic logging ===


logging.Formatter.converter = time.gmtime

if os.environ.get("DEBUG", "false") == "true":
    log_level = logging.DEBUG
else:
    log_level = logging.INFO

log_file = "/var/log/fairdata-download-v3/core.log"

logging.basicConfig(
    level=log_level,
    filename=log_file,
    filemode="a",
    format="%(asctime)s download %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
    force=True,
)

logger = logging.getLogger("core")


PROJECT_USER_PREFIX = 'PSO_'
STAGING_FOLDER_SUFFIX = '+'
BASE62_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
SIGNATURE_LENGTH = 16


# All Fairdata RO-Crate profiles are aligned by the same version
FAIRDATA_PROFILE_VERSION = "1.0"


def new_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_required_env_var(var_name: str):
    value = os.environ.get(var_name)
    if not value:
        raise ValueError(f"Error: {var_name} is undefined")
    return value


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


def get_iso_datetime_from_unixtime(unixtime: int) -> str:
    """Converts a Unix timestamp integer to an ISO 8601 UTC Zulu string."""
    return datetime.fromtimestamp(unixtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_service_domain(download_host) -> str:
    simulate_production = os.environ.get('SIMULATE_PRODUCTION', "false") == "true"
    if simulate_production:
        domain = "fairdata.fi"
    else:
        fqdn_no_port = download_host.split(':', 1)[0]
        parts = fqdn_no_port.split('.')
        domain = '.'.join(parts[1:]) if parts and len(parts) > 1 else fqdn_no_port
    return domain


def make_read_only(directory: str):
    """
    Recursively removes write permissions for everyone (owner, group, others) from the specified directory tree
    """
    if not os.path.exists(directory):
        raise FileNotFoundError(f"Target path '{directory}' does not exist.")

    if os.path.islink(directory):
            print(f"Skipping root path '{directory}' because it is a symlink.")
            return

    # Mask to unset user, group, and other write bits
    write_mask = ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)

    for root, dirs, files in os.walk(directory):
        # Remove write permissions from files
        for file in files:
            file_path = os.path.join(root, file)
            if os.path.islink(file_path):
                continue
            try:
                current_mode = os.stat(file_path).st_mode
                os.chmod(file_path, current_mode & write_mask)
            except OSError as e:
                msg = f"Error: Failed to make file read-only: {file_path}: {e}"
                print(msg, file=sys.stderr)
                logger.error(msg)
                raise Exception(msg)

        # Remove write permissions from subdirectories
        for d in dirs:
            dir_path = os.path.join(root, d)
            if os.path.islink(dir_path):
                continue
            try:
                current_mode = os.stat(dir_path).st_mode
                os.chmod(dir_path, current_mode & write_mask)
            except OSError as e:
                msg = f"Error: Failed to make directory read-only: {dir_path}: {e}"
                print(msg, file=sys.stderr)
                logger.error(msg)
                raise Exception(msg)

    # Remove write permissions from the root directory itself
    try:
        root_mode = os.stat(directory).st_mode
        os.chmod(directory, root_mode & write_mask)
    except OSError as e:
        msg = f"Error: Failed to lock root directory: {directory}: {e}"
        print(msg, file=sys.stderr)
        logger.error(msg)
        raise Exception(msg)


def make_read_write(directory: str):
    """
    Recursively restores read-write permissions ONLY for the owner to the specified directory tree.
    Silently skips chmod on files/directories owned by other users (e.g., apache).
    """
    if not os.path.exists(directory):
        raise FileNotFoundError(f"Target path '{directory}' does not exist.")

    if os.path.islink(directory):
        print(f"Skipping root path '{directory}' because it is a symlink.")
        return

    # Bitwise OR mask to explicitly add Owner Write, and strip group/other write
    owner_write_bit = stat.S_IWUSR
    strip_others_mask = ~(stat.S_IWGRP | stat.S_IWOTH)

    # 1. Elevate the root directory first so we can access its contents
    try:
        root_mode = os.stat(directory).st_mode
        os.chmod(directory, (root_mode | owner_write_bit) & strip_others_mask)
    except OSError as e:
        if e.errno != errno.EPERM:  # EPERM = 1 (Operation not permitted)
            msg = f"Error: Failed to unlock root directory: {directory}: {e}"
            print(msg, file=sys.stderr)
            logger.error(msg)
            raise Exception(msg)

    for root, dirs, files in os.walk(directory):
        # 2. Elevate subdirectories immediately as we encounter them
        for d in dirs:
            dir_path = os.path.join(root, d)
            if os.path.islink(dir_path):
                continue
            try:
                current_mode = os.stat(dir_path).st_mode
                os.chmod(dir_path, (current_mode | owner_write_bit) & strip_others_mask)
            except OSError as e:
                if e.errno != errno.EPERM:
                    msg = f"Error: Failed to restore directory permissions: {dir_path}: {e}"
                    print(msg, file=sys.stderr)
                    logger.error(msg)
                    raise Exception(msg)

        # 3. Restore write permissions to files
        for file in files:
            file_path = os.path.join(root, file)
            if os.path.islink(file_path):
                continue
            try:
                current_mode = os.stat(file_path).st_mode
                os.chmod(file_path, (current_mode | owner_write_bit) & strip_others_mask)
            except OSError as e:
                if e.errno != errno.EPERM:  # Ignore EPERM on apache-owned sentinel files
                    msg = f"Error: Failed to restore file permissions: {file_path}: {e}"
                    print(msg, file=sys.stderr)
                    logger.error(msg)
                    raise Exception(msg)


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


def base62_encode(b: bytes) -> str:
    """Encode bytes into a Base62 string."""
    num = int.from_bytes(b, "big")
    if num == 0:
        return BASE62_ALPHABET[0]
    arr = []
    base = len(BASE62_ALPHABET)
    while num:
        num, rem = divmod(num, base)
        arr.append(BASE62_ALPHABET[rem])
    arr.reverse()
    return "".join(arr)


def base62_decode(s: str) -> bytes:
    """Decode Base62 string back to bytes."""
    num = 0
    base = len(BASE62_ALPHABET)
    for c in s:
        num = num * base + BASE62_ALPHABET.index(c)
    # compute minimum number of bytes needed
    length = (num.bit_length() + 7) // 8
    return num.to_bytes(length, "big")


def encode_signed_token(token_secret: str, payload: dict) -> str:
    """
    Create a signed, Base62-encoded token from the given JSON payload.
    Returns a compact alphanumeric token.
    """

    token_secret_bytes = token_secret.encode("utf-8")

    # Serialize payload
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode()

    # Compute truncated HMAC-SHA256 signature
    sig = hmac.new(token_secret_bytes, payload_bytes, hashlib.sha256).digest()[:SIGNATURE_LENGTH]

    # Combine payload and signature, then encode as Base62
    combined = payload_bytes + sig
    token = base62_encode(combined)

    return token


def decode_signed_token(token_secret: str, token: str) -> dict:
    """
    Decode and verify the HMAC signature of a Base62 token.
    Returns the decoded JSON payload if the signature is valid.
    Throws an exception if invalid.
    """

    token_secret_bytes = token_secret.encode("utf-8")
    combined = base62_decode(token)

    if len(combined) <= SIGNATURE_LENGTH:
        raise Exception("Malformed token")

    # Split payload and signature
    payload_bytes = combined[:-SIGNATURE_LENGTH]
    sig = combined[-SIGNATURE_LENGTH:]

    # Verify HMAC signature
    expected_sig = hmac.new(token_secret_bytes, payload_bytes, hashlib.sha256).digest()[:SIGNATURE_LENGTH]
    if not hmac.compare_digest(sig, expected_sig):
        raise Exception("Invalid signature")

    # Parse JSON payload
    try:
        payload = json.loads(payload_bytes.decode())
    except Exception as e:
        raise ValueError("Invalid payload format") from e

    return payload


def _build_metax_headers() -> dict[str, str]:
    # Be clear in Metax requests that they are from the download service
    headers = {"User-Agent": "Fairdata-Download-Service/3 (+https://www.fairdata.fi/)"}
    metax_pass = os.getenv("METAX_PASS")
    if metax_pass:
        headers["Authorization"] = f"Token {metax_pass}"
    return headers


def fetch_metax_dataset(dataset_id: str) -> dict:
    """
    Fetches dataset metadata from Metax or local test files.
    """
    environment = os.getenv("ENVIRONMENT")
    test_dataset_id = os.getenv("TEST_DATASET_ID")

    # Non-production mock handling
    if environment != "PRODUCTION" and dataset_id == test_dataset_id:
        test_file = os.getenv("TEST_DATASET_JSON")
        if test_file and os.path.exists(test_file):
            with open(test_file, "r") as f:
                return json.load(f)

    metax_url = get_required_env_var("METAX_URL").rstrip("/")
    headers = _build_metax_headers()

    url = f"{metax_url}/datasets/{dataset_id}"
    response = requests.get(url, headers=headers)

    if response.status_code == 404:
        raise Exception("The specified dataset does not exist")

    if not response.ok:
        raise Exception("Failed to retrieve dataset details from Metax")

    return response.json()


def fetch_metax_dataset_files(dataset_id: str) -> list[dict]:
    """
    Fetches files associated with a dataset from Metax or local test files.
    """
    environment = os.getenv("ENVIRONMENT")
    test_dataset_id = os.getenv("TEST_DATASET_ID")

    # Non-production mock handling
    if environment != "PRODUCTION" and dataset_id == test_dataset_id:
        test_file = os.getenv("TEST_DATASET_FILES_JSON")
        if test_file and os.path.exists(test_file):
            with open(test_file, "r") as f:
                return json.load(f)

    metax_url = get_required_env_var("METAX_URL").rstrip("/")
    headers = _build_metax_headers()

    url = f"{metax_url}/datasets/{dataset_id}/files?pagination=false"
    response = requests.get(url, headers=headers)

    if not response.ok:
        raise Exception(f"Query to Metax failed: {response.status_code} {response.text}")

    return response.json()


def dataset_share_is_available(dataset_id: str) -> bool:

    # Check for attached dataset RO-Crate metadata checksum sentinel file
    if not os.path.exists(f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json.sha256"):
        return False

    return True


def generate_temporary_dataset_share_access_id() -> str:
    """
    Generate a new temporary dataset share access id which is not in use for any other share.
    """

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")

    if not download_cache_root:
        raise Exception("DOWNLOAD_CACHE_DIR is not defined in the configuration")

    access_webdav_root = os.path.join(download_cache_root, "temporary-share-access-webdav")

    chars = string.ascii_lowercase + string.digits

    while True:
        access_id = ''.join(random.choices(chars, k=6))
        share_path = os.path.join(access_webdav_root, access_id)
        if not os.path.isdir(share_path):
            return access_id


def generate_temporary_dataset_share_access_token(access_id: str, lifespan: int = None) -> str:
    """
    Generate a compact alphanumeric token containing temporary dataset share access_id and expiration.
    """

    if lifespan:
        max_lifespan = int(get_required_env_var("DATASET_SHARE_ACCESS_TOKEN_MAX_LIFESPAN"))
        if lifespan > max_lifespan:
            lifespan = max_lifespan
    else:
        lifespan = int(get_required_env_var("DATASET_SHARE_ACCESS_TOKEN_LIFESPAN"))

    expiration = int(time.time()) + lifespan * 24 * 3600
    payload = {"id": access_id, "exp": expiration}
    secret = get_required_env_var("DATASET_SHARE_ACCESS_TOKEN_SECRET")

    return encode_signed_token(secret, payload)


def validate_temporary_dataset_share_access_token(access_id: str, access_token: str):
    """
    Validate the temporary dataset access token and return token expiration if valid.
    Throws exception if invalid or expired.
    """

    if not access_id:
        raise ValueError("Invalid access_id")

    if not access_token:
        raise ValueError("Invalid access_token")

    token_secret = get_required_env_var("DATASET_SHARE_ACCESS_TOKEN_SECRET")

    payload = decode_signed_token(token_secret, access_token)

    # Validate expiration
    if payload.get("exp") is None or payload["exp"] < time.time():
        raise ValueError("Expired token")

    # Validate access ID
    if payload.get("id") != access_id:
        raise ValueError("Invalid access id")

    # Validate recorded access token
    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    temporary_share_access_auth_root = os.path.join(download_cache_root, "temporary-share-access-auth")
    auth_token_file = os.path.join(temporary_share_access_auth_root, f"{access_id}.token")

    if not os.path.exists(auth_token_file):
        raise ValueError("Non-existent share access token file")

    with open(auth_token_file, "r", encoding="utf-8") as f:
        auth_token = f.read().strip()

    if auth_token != access_token:
        raise Exception("Invalid access token")

    # Token is valid, return expiration timestamp
    return payload["exp"]


def generate_temporary_dataset_share_access(dataset_id: str, lifespan: int = None):

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")

    dataset_share_dir = os.path.join(download_cache_root, "dataset-shares", dataset_id)
    sentinel_file_path = os.path.join(dataset_share_dir, "ro-crate-metadata.json.sha256")

    if not os.path.isdir(dataset_share_dir):
        raise Exception(f"No dataset share exists for the specified dataset {dataset_id}")

    if not os.path.isfile(sentinel_file_path):
        raise Exception(f"The dataset share for the specified dataset {dataset_id} is not ready for use")

    access_webdav_root = os.path.join(download_cache_root, "temporary-share-access-webdav")
    temporary_share_access_auth_root = os.path.join(download_cache_root, "temporary-share-access-auth")

    if not os.path.exists(access_webdav_root):
        os.makedirs(access_webdav_root, exist_ok=True)
        fix_permissions(access_webdav_root)

    if not os.path.exists(temporary_share_access_auth_root):
        os.makedirs(temporary_share_access_auth_root, exist_ok=True)
        fix_permissions(temporary_share_access_auth_root)

    access_id = generate_temporary_dataset_share_access_id()

    if not access_id:
        raise Exception("Failed to generate new temporary dataset share access id")

    if not lifespan:
        lifespan_env = get_required_env_var("DATASET_SHARE_ACCESS_TOKEN_LIFESPAN")
        lifespan = int(lifespan_env)

    access_token = generate_temporary_dataset_share_access_token(access_id, lifespan)

    if not access_token:
        raise Exception("Failed to generate new temporary dataset share access token")

    auth_token_file = os.path.join(temporary_share_access_auth_root, f"{access_id}.token")
    with open(auth_token_file, "w") as f:
        f.write(access_token)
    os.chmod(auth_token_file, 0o400)

    auth_dataset_file = os.path.join(temporary_share_access_auth_root, f"{access_id}.dataset")
    with open(auth_dataset_file, "w") as f:
        f.write(dataset_id)
    os.chmod(auth_dataset_file, 0o400)

    try:
        expiration = validate_temporary_dataset_share_access_token(access_id, access_token)
    except Exception:
        raise Exception("Failed to extract expiration timestamp from new temporary dataset access token")

    auth_expiration_file = os.path.join(temporary_share_access_auth_root, f"{access_id}.expiration")
    with open(auth_expiration_file, "w") as f:
        f.write(str(expiration))
    os.chmod(auth_expiration_file, 0o400)

    access_webdav_root = os.path.join(download_cache_root, "temporary-share-access-webdav", access_id)
    os.makedirs(access_webdav_root, exist_ok=True)

    link_path = os.path.join(access_webdav_root, dataset_id)

    try:
        os.symlink(dataset_share_dir, link_path)
    except FileExistsError:
        os.remove(link_path)
        os.symlink(dataset_share_dir, link_path)

    access_webdav_sessions_dir = os.path.join(access_webdav_root, ".webdav_sessions")
    os.makedirs(access_webdav_sessions_dir, exist_ok=True)

    fix_permissions(access_webdav_root)

    publish_metrics_event(f"{dataset_id} / ACCESS / {access_id}")

    logger.info(f"Generated new temporary share access: {dataset_id} {access_id} {get_iso_datetime_from_unixtime(expiration)}")

    return {
        "dataset_id": dataset_id,
        "access_id": access_id,
        "access_token": access_token,
        "expiration": expiration,
        "access_webdav_root": access_webdav_root
    }


def generate_temporary_dataset_share_access_details(dataset_id: str, scope: str, access_id: str, access_token: str):

    if scope:
        scope = scope.strip('/')

    logger.debug(f"GENERATE DETAILS PARAMETERS dataset_id={dataset_id}, scope={scope}, access_id={access_id}, access_token={access_token}")

    expiration = validate_temporary_dataset_share_access_token(access_id, access_token)
    expires_utc = datetime.fromtimestamp(expiration, timezone.utc)
    expires_iso = expires_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Construct URLs and commands

    download_host = get_required_env_var("DOWNLOAD_HOST")
    sitemap_url = f"https://{download_host}/sitemap.xml"
    resourcelist_url = f"https://{download_host}/.well-known/resourcesync/resourcelist.xml"
    changelist_url = f"https://{download_host}/.well-known/resourcesync/changelist.xml"
    preview_url = f"https://{download_host}/api/preview/{dataset_id}"
    metadata_url = f"https://{download_host}/api/metadata/{dataset_id}"
    download_url = f"https://{download_host}/api/download?access_id={access_id}&access_token={access_token}"

    rclone_copy_command = "copy"

    if scope:
        encoded_scope = urllib.parse.quote(scope, safe="")
        download_url += f"&scope={encoded_scope}"
        share_path = f"{dataset_id}/dataset/{scope}"
        target = scope.split("/")[-1]
        base_dir = os.path.join(get_required_env_var("DOWNLOAD_CACHE_DIR"), "dataset-shares", dataset_id, "dataset")
        scope_path = os.path.abspath(os.path.join(base_dir, scope))
        logger.debug(f"Scope path: '{scope_path}'")
        if not scope_path.startswith(base_dir) or not os.path.exists(scope_path):
            msg = f"Invalid scope: '{scope}'"
            logger.debug(msg)
            raise ValueError(msg)
        if os.path.isfile(scope_path):
            rclone_copy_command = "copyto"
        logger.debug(f"Rclone copy command: '{rclone_copy_command}'")
    else:
        share_path = dataset_id
        target = dataset_id

    curl_cmd = f"curl -f -O -J --progress-bar '{download_url}'"
    wget_cmd = f"wget --content-disposition --show-progress '{download_url}'"
    rclone_ls = (
        f"rclone ls ':webdav:{share_path}' --webdav-url 'https://{download_host}/webdav/{access_id}' "
        f"--webdav-user {access_id} --webdav-pass $(rclone obscure {access_token}) --config /dev/null"
    )
    rclone_copy = (
        f"rclone {rclone_copy_command} ':webdav:{share_path}' './{target}' "
        f"--header 'Accept-Encoding: identity' " # Fixes .Rdata size mismatch with 9.7 kernel FUSE updates
        f"--webdav-url 'https://{download_host}/webdav/{access_id}' "
        f"--webdav-user {access_id} --webdav-pass $(rclone obscure {access_token}) "
        f"--config /dev/null --progress --no-traverse --log-level NOTICE "
    )
    rclone_mount = (
        f"mkdir ./{target}; "
        f"rclone mount ':webdav:{share_path}' ./{target} "
        f"--header 'Accept-Encoding: identity' " # Fixes .Rdata size mismatch with 9.7 kernel FUSE updates
        f"--webdav-url 'https://{download_host}/webdav/{access_id}' --webdav-user {access_id} "
        f"--webdav-pass $(rclone obscure {access_token}) --config /dev/null "
        f"--dir-cache-time 60s --vfs-cache-mode full --vfs-cache-max-age 1h "
        f"--vfs-cache-max-size 2G --poll-interval 0 --read-only "
        f"--no-modtime --umask 022 --allow-other; "
        f"umount ./{target}; rmdir ./{target} "
    )

    # Mount instructions (specific to share)

    snippet = 'style="font-family: Arial, Helvetica, sans-serif; font-weight: 100; font-style: normal; line-height: 1.5;"'
    label_bold = 'style="display: inline-block; width: 8ch; text-align: left; margin-right: 0.5em;"'
    label_bold_long = 'style="display: inline-block; width: 12ch; text-align: left; margin-right: 0.5em;"'

    windows_mount_en = f"""
<div {snippet}>
    <p>
        To mount the dataset locally in Windows:
    </p>
    <p>
        <ol>
            <li>Open File Explorer</li>
            <li>Right click on ”Network” in the left sidebar and select ”Map Network Drive”</li>
            <li>In the ”Folder” field, enter <code>\\\\{download_host}@SSL\\webdav\\{access_id}</code>, select the option ”Connect using different credentials”, and click ”Finish”</li>
            <li>When prompted for credentials, enter the following:<br>
                <b {label_bold}>Username:</b> <code>{access_id}</code><br>
                <b {label_bold}>Password:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        The successfully mounted dataset will appear under <code class="nocopy">This&nbsp;PC</code> with the chosen drive letter and
        the dataset will be available in the subfolder <code class="nocopy">{dataset_id}</code>.
    </p>
</div>
"""
    windows_mount_fi = f"""
<div {snippet}>
    <p>
        Aineiston liittäminen paikallisesti Windowsissa:
    </p>
    <p>
        <ol>
            <li>Avaa Resurssienhallinta</li>
            <li>Napsauta hiiren kakkospainikkeella vasemman sivupalkin kohtaa ”Verkko” ja valitse ”Yhdistä verkkolevyyn”</li>
            <li>Kirjoita ”Kansio”-kenttään <code>\\\\{download_host}@SSL\\webdav\\{access_id}</code>, valitse vaihtoehto ”Muodosta yhteys eri tunnistetiedoilla” ja napsauta ”Valmis”</li>
            <li>Kun järjestelmä kysyy tunnistetietoja, syötä seuraavat tiedot:<br>
                <b {label_bold}>Käyttäjänimi:</b> <code>{access_id}</code><br>
                <b {label_bold}>Salasana:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        Liitetty aineisto näkyy <code class="nocopy">Tämä&nbsp;PC</code> -kohdassa valitulla asemakirjaimella ja aineisto on
        saatavilla alikansiossa <code class="nocopy">{dataset_id}</code>.
    </p>
</div>
"""
    windows_mount_sv = f"""
<div {snippet}>
    <p>
        Så här monterar du datasetet i Windows:
    </p>
    <p>
        <ol>
            <li>Öppna Utforskaren</li>
            <li>Högerklicka på ”Nätverk” i sidofältet till vänster och välj ”Anslut nätverksenhet”</li>
            <li>Ange <code>\\\\{download_host}@SSL\\webdav\\{access_id}</code> i fältet ”Mapp”, markera ”Anslut med andra autentiseringsuppgifter” och klicka på ”Slutför”</li>
            <li>Ange följande när du ombeds logga in:<br>
                <b {label_bold}>Användarnamn:</b> <code>{access_id}</code><br>
                <b {label_bold}>Lösenord:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        Det monterade datasetet visas under <code class="nocopy">Den&nbsp;här&nbsp;datorn</code> med den enhetsbokstav du valde,
        och datasetet finns i undermappen <code class="nocopy">{dataset_id}</code>.
    </p>
</div>
"""

    macos_mount_en = f"""
<div {snippet}>
    <p>
        To mount the dataset locally in MacOS:
    </p>
    <p>
        <ol>
            <li>Open the Finder and type Command-K or from the "Go" menu select "Connect to Server"</li>
            <li>In the server URL input field, enter <code>https://{download_host}/webdav/{access_id}</code> and click "Connect"</li>
            <li>When prompted for credentials, enter the following:<br>
                <b {label_bold}>Name:</b> <code>{access_id}</code><br>
                <b {label_bold}>Password:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        The successfully mounted dataset will be accessible as <code class="nocopy">/Volumes/{access_id}/{dataset_id}</code>
    </p>
</div>
"""
    macos_mount_fi = f"""
<div {snippet}>
    <p>
        Aineiston liittäminen paikallisesti MacOS:ssa:
    </p>
    <p>
        <ol>
            <li>Avaa Finder ja paina Command-K tai valitse "Go" → "Connect to Server"</li>
            <li>Kirjoita palvelimen URL-kenttään <code>https://{download_host}/webdav/{access_id}</code> ja napsauta "Connect"</li>
            <li>Kirjautumista pyydettäessä anna seuraavat tiedot:<br>
                <b {label_bold}>Nimi:</b> <code>{access_id}</code><br>
                <b {label_bold}>Salasana:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        Liitetty aineisto on käytettävissä polussa <code class="nocopy">/Volumes/{access_id}/{dataset_id}</code>
    </p>
</div>
"""
    macos_mount_sv = f"""
<div {snippet}>
    <p>
        Så här monterar du datasetet i macOS:
    </p>
    <p>
        <ol>
            <li>Öppna Finder och tryck Kommando-K, eller välj ”Anslut till server” i menyn ”Gå”</li>
            <li>Ange <code>https://{download_host}/webdav/{access_id}</code> som serveradress och klicka på ”Anslut”</li>
            <li>Ange följande när du ombeds logga in:<br>
                <b {label_bold}>Namn:</b> <code>{access_id}</code><br>
                <b {label_bold}>Lösenord:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        Det monterade datasetet finns sedan i <code class="nocopy">/Volumes/{access_id}/{dataset_id}</code>
    </p>
</div>
"""

    linux_mount_en = f"""
<div {snippet}>
    <p>
        To mount the dataset locally in Linux Ubuntu (GNOME/Nautilus):
    </p>
    <p>
        <ol>
            <li>Open the <b>Files</b> application (Nautilus)</li>
            <li>From the left sidebar, click <b>Other Locations</b></li>
            <li>At the bottom, in the "Connect to Server" field, enter
            <code>davs://{access_id}@{download_host}/webdav/{access_id}</code>
            and click <b>Connect</b></li>
            <li>When prompted, choose <b>Registered User</b> and enter:<br>
                <b {label_bold}>Username:</b> <code>{access_id}</code><br>
                <b {label_bold}>Password:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        The mounted dataset will appear in the left sidebar under "Other Locations" as <code class="nocopy">{access_id}</code> and can be
        accessed under <code class="nocopy">/run/user/&lt;uid&gt;/gvfs/dav:host={download_host},ssl=true,user={access_id},prefix=%2Fwebdav/{access_id}/{dataset_id}</code>.
    </p>
    <p>
        Other variants of Linux should work similarly. Consult the user documentation for your specific variant of
        Linux or Linux windowing environment for specific instructions regarding how to mount remote shares over WebDAV.
    </p>
</div>
"""
    linux_mount_fi = f"""
<div {snippet}>
    <p>
        Aineiston liittäminen paikallisesti Linux Ubuntussa (GNOME/Nautilus):
    </p>
    <p>
        <ol>
            <li>Avaa <b>Files</b>-sovellus (Nautilus)</li>
            <li>Vasemman sivupalkin kautta valitse <b>Other Locations</b></li>
            <li>Alareunassa "Connect to Server" -kenttään kirjoita
                <code>davs://{access_id}@{download_host}/webdav/{access_id}</code>
                ja napsauta <b>Connect</b></li>
            <li>Kirjautumista pyydettäessä valitse <b>Registered User</b> ja anna:<br>
                <b {label_bold_long}>Käyttäjätunnus:</b> <code>{access_id}</code><br>
                <b {label_bold_long}>Salasana:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        Liitetty aineisto näkyy vasemmassa sivupalkissa "Other Locations" -kohdassa nimellä <code class="nocopy">{access_id}</code>
        ja siihen pääsee käsiksi polusta
        <code class="nocopy">/run/user/&lt;uid&gt;/gvfs/dav:host={download_host},ssl=true,user={access_id},prefix=%2Fwebdav/{access_id}/{dataset_id}</code>.
    </p>
    <p>
        Muiden Linux-jakeluiden tulisi toimia samankaltaisesti. Katso käyttöohjeet omalle Linux-variantillesi tai
        työpöytäympäristöllesi WebDAV-jaon liittämistä varten.
    </p>
</div>
"""
    linux_mount_sv = f"""
<div {snippet}>
    <p>
        Så här monterar du datasetet i Ubuntu (GNOME/Nautilus):
    </p>
    <p>
        <ol>
            <li>Öppna programmet <b>Filer</b> (Nautilus)</li>
            <li>Klicka på <b>Andra platser</b> i sidofältet till vänster</li>
            <li>Ange
                <code>davs://{access_id}@{download_host}/webdav/{access_id}</code>
                i fältet ”Anslut till server” längst ner och klicka på <b>Anslut</b></li>
            <li>Välj <b>Registrerad användare</b> när du ombeds logga in och ange:<br>
                <b {label_bold_long}>Användarnamn:</b> <code>{access_id}</code><br>
                <b {label_bold_long}>Lösenord:</b> <code>{access_token}</code></li>
        </ol>
    </p>
    <p>
        Det monterade datasetet visas i sidofältet under ”Andra platser” som <code class="nocopy">{access_id}</code> och finns
        i <code class="nocopy">/run/user/&lt;uid&gt;/gvfs/dav:host={download_host},ssl=true,user={access_id},prefix=%2Fwebdav/{access_id}/{dataset_id}</code>.
    </p>
    <p>
        Andra Linuxdistributioner fungerar på ungefär samma sätt. Se dokumentationen för din distribution eller
        skrivbordsmiljö för hur du monterar en WebDAV-resurs.
    </p>
</div>
"""

    rclone_mount_en = f"""
<div {snippet}>
    <p>
        To mount the dataset locally using rclone, execute the following command in a terminal:
    </p>
    <p>
        <code class="nocopy">{rclone_mount}</code>
    </p>
    <p>
        The successfully mounted dataset will be available in <code class="nocopy">./{target}</code>
    </p>
</div>
"""
    rclone_mount_fi = f"""
<div {snippet}>
    <p>
        Liittääksesi aineiston paikallisesti rclonen avulla, suorita seuraava komento terminaalissa:
    </p>
    <p>
        <code class="nocopy">{rclone_mount}</code>
    </p>
    <p>
        Onnistuneesti liitetty aineisto on saatavilla kohteessa <code class="nocopy">./{target}</code>
    </p>
</div>
"""
    rclone_mount_sv = f"""
<div {snippet}>
    <p>
        Montera datasetet med rclone genom att köra följande kommando i en terminal:
    </p>
    <p>
        <code class="nocopy">{rclone_mount}</code>
    </p>
    <p>
        Det monterade datasetet finns sedan i <code class="nocopy">./{target}</code>
    </p>
</div>
"""

    rclone_copy_en = f"""
<div {snippet}>
    <p>
        To download the dataset using rclone, execute the following command in a terminal:
    </p>
    <p>
        <code class="nocopy">{rclone_copy}</code>
    </p>
    <p>
        The successfully downloaded dataset will be available in <code class="nocopy">./{dataset_id}</code>
    </p>
</div>
"""
    rclone_copy_fi = f"""
<div {snippet}>
    <p>
        Ladataksesi aineiston rclonen avulla, suorita seuraava komento terminaalissa:
    </p>
    <p>
        <code class="nocopy">{rclone_copy}</code>
    </p>
    <p>
        Onnistuneesti ladattu aineisto on saatavilla kohteessa <code class="nocopy">./{dataset_id}</code>
    </p>
</div>
"""
    rclone_copy_sv = f"""
<div {snippet}>
    <p>
        Ladda ner datasetet med rclone genom att köra följande kommando i en terminal:
    </p>
    <p>
        <code class="nocopy">{rclone_copy}</code>
    </p>
    <p>
        Det nedladdade datasetet finns sedan i <code class="nocopy">./{dataset_id}</code>
    </p>
</div>
"""

    return {
        "dataset_id": dataset_id,
        "scope": scope,
        "access_id": access_id,
        "access_token": access_token,
        "expires": expires_iso,
        "sitemap_url": sitemap_url,
        "resourcelist_url": resourcelist_url,
        "changelist_url": changelist_url,
        "preview_url": preview_url,
        "metadata_url": metadata_url,
        "download_url": download_url,
        "curl": curl_cmd,
        "wget": wget_cmd,
        "rclone_ls": rclone_ls,
        "rclone_copy": rclone_copy,
        "rclone_mount": rclone_mount,
        "windows_mount_en": windows_mount_en,
        "windows_mount_fi": windows_mount_fi,
        "windows_mount_sv": windows_mount_sv,
        "macos_mount_en": macos_mount_en,
        "macos_mount_fi": macos_mount_fi,
        "macos_mount_sv": macos_mount_sv,
        "linux_mount_en": linux_mount_en,
        "linux_mount_fi": linux_mount_fi,
        "linux_mount_sv": linux_mount_sv,
        "rclone_mount_en": rclone_mount_en,
        "rclone_mount_fi": rclone_mount_fi,
        "rclone_mount_sv": rclone_mount_sv,
        "rclone_copy_en": rclone_copy_en,
        "rclone_copy_fi": rclone_copy_fi,
        "rclone_copy_sv": rclone_copy_sv
    }


def revoke_temporary_dataset_share_access(access_id: str) -> None:
    """
    Revoke the specified temporary dataset share access
    """

    if not access_id:
        raise ValueError(f"Invalid access_id value: '{access_id}'")

    auth_suffixes = ["token", "dataset", "expiration"]

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    webdav_root = os.path.join(download_cache_root, "temporary-share-access-webdav", access_id)
    auth_root = os.path.join(download_cache_root, "temporary-share-access-auth")

    if not os.path.isdir(webdav_root):
        msg = f"The specified temporary dataset share access {access_id} does not exist"
        print(msg, file=sys.stderr)
        logger.error(msg)
        raise Exception("Invalid access token")

    success = True

    print(f"Removing access folder and authentication files for temporary dataset share access {access_id} ...")
    try:

        # Restore write permissions to allow shutil/os to remove files cleanly
        make_read_write(webdav_root)

        for suffix in auth_suffixes:
            file_path = os.path.join(auth_root, f"{access_id}.{suffix}")
            if os.path.exists(file_path):
                os.chmod(file_path, os.stat(file_path).st_mode | stat.S_IWUSR)

        # Remove the core share folder directory tree
        shutil.rmtree(webdav_root)
    except Exception as e:
        success = False
        print(f"Failed to remove folder for temporary dataset share access {access_id}: {e}", file=sys.stderr)

    # Remove the metadata/authentication tracker files
    for suffix in auth_suffixes:
        file_path = os.path.join(auth_root, f"{access_id}.{suffix}")
        try:
            if os.path.lexists(file_path):
                os.remove(file_path)
        except Exception as e:
            success = False
            print(f"Failed to remove temporary share access authentication file {file_path}: {e}", file=sys.stderr)

    if not success:
        msg = f"Failed to revoke temporary dataset share access {access_id}"
        print(msg, file=sys.stderr)
        raise Exception(msg)

    msg = f"Revoked temporary dataset share access: {access_id}"
    print(msg)
    logger.info(msg)


def revoke_all_temporary_dataset_share_access(dataset_id: str | None = None) -> None:
    """
    Revoke all temporary dataset shares access from the cache, optionally limited to a specific dataset
    """

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    access_webdav_root = os.path.join(download_cache_root, "temporary-share-access-webdav")
    auth_root = os.path.join(download_cache_root, "temporary-share-access-auth")

    if not os.path.isdir(access_webdav_root):
        print("No temporary dataset share access root directory found, exiting.")
        return

    # Loop through directories found inside temporary-share-access-webdav
    for access_id in os.listdir(access_webdav_root):
        share_path = os.path.join(access_webdav_root, access_id)

        # Ensure it's a directory item, ignoring hidden or loose sidecar artifacts if any
        if not os.path.isdir(share_path):
            continue

        dataset_mapping_file = os.path.join(auth_root, f"{access_id}.dataset")

        try:
            with open(dataset_mapping_file, "r", encoding="utf-8") as f:
                share_dataset_id = f.read().strip()
        except Exception:
            print(f"Failed to read dataset ID for temporary share access {access_id}, skipping", file=sys.stderr)
            continue

        if not share_dataset_id:
            print(f"Failed to read dataset ID for temporary share access {access_id}, skipping", file=sys.stderr)
            continue

        # Evaluate filter criteria match
        flush_target = False
        if not dataset_id:
            flush_target = True
        elif share_dataset_id == dataset_id:
            flush_target = True

        if flush_target:
            print(f"Revoking temporary dataset share access {access_id} for dataset {share_dataset_id}")
            try:
                revoke_temporary_dataset_share_access(access_id)
            except Exception as e:
                print(f"Failed to revoke temporary share access {access_id}: {e}, skipping", file=sys.stderr)
                continue


def authorize_temporary_dataset_share_access(
        dataset_id: str,
        scope: str = None,
        access_id: str = None,
        access_token: str = None,
        lifespan: int = None
    ):

    if scope and scope.startswith('/'):
        scope = scope.lstrip('/')

    logger.debug(f"AUTHORIZE PARAMETERS dataset_id={dataset_id}, scope={scope}, access_id={access_id}, access_token={access_token}, lifespan={lifespan}")

    if not lifespan:
        lifespan_env = get_required_env_var("DATASET_SHARE_ACCESS_TOKEN_LIFESPAN")
        lifespan = int(lifespan_env)

    expiration = None

    if access_id and access_token:
        try:
            expiration = validate_temporary_dataset_share_access_token(access_id, access_token)
        except:
            expiration = None

    # if no access_id + access_token were provided, or the provided access_id + access_token are invalid (no expiration obtained)
    # then generate a new temporary dataset share

    if not expiration:
        access_details = generate_temporary_dataset_share_access(dataset_id, lifespan)
        access_id = access_details['access_id']
        access_token= access_details['access_token']
        expiration = validate_temporary_dataset_share_access_token(access_id, access_token)

    if not (access_id and access_token and expiration):
        raise Exception (f"Failed to create new temporary dataset share for dataset {dataset_id}")

    details = generate_temporary_dataset_share_access_details(dataset_id, scope, access_id, access_token)

    if scope:
        publish_metrics_event(f"{dataset_id} / AUTHORIZE / {normalize_metrics_event_pathname(scope)} / {access_id}")
        logger.info(f"Authorized temporary share access: {dataset_id} {access_id} {scope}")
    else:
        publish_metrics_event(f"{dataset_id} / AUTHORIZE / {access_id}")
        logger.info(f"Authorized temporary share access: {dataset_id} {access_id}")

    return (details)


def get_pref_label(pref_label_obj: dict) -> str | None:
    if not pref_label_obj:
        return None
    if isinstance(pref_label_obj, dict):
        if "en" in pref_label_obj:
            return pref_label_obj["en"]
        for v in pref_label_obj.values():
            if isinstance(v, str) and v:
                return v
    return None


def convert_iso_timestamp_to_date(s: str | None) -> str:
    if not s:
        return ""
    try:
        if s.endswith("Z"):
            s2 = s[:-1] + "+00:00"
        else:
            s2 = s
        dt = datetime.fromisoformat(s2)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return str(s)[:10]


def make_executable(path):
    st = os.stat(path)
    os.chmod(path, st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def mirror_dataset_files(dataset_id, dataset_files, frozen_area_root, dataset_share_root):
    test_dataset_id = os.environ.get("TEST_DATASET_ID")
    simulate_links = os.environ.get("SIMULATE_DATASET_SHARE_FILE_LINKS") == "true" and dataset_id != test_dataset_id
    if dataset_id == test_dataset_id:
        frozen_area_root = os.environ.get("TEST_DATASET_FROZEN_AREA_ROOT", "")
    dataset_content_root = f"{dataset_share_root}/dataset"
    os.makedirs(dataset_content_root, exist_ok=True)
    for dataset_file in dataset_files:
        relative_pathname = dataset_file.get("pathname").lstrip(os.sep)
        if not relative_pathname:
            raise Exception("Error: Dataset file does not have a relative pathname")
        source_pathname = os.path.join(frozen_area_root, relative_pathname)
        target_pathname = os.path.join(dataset_content_root, relative_pathname)
        # Skip files that already have links (when adding new files for cumulative datasets)
        if os.path.exists(target_pathname):
            continue
        if simulate_links or os.path.exists(source_pathname):
            os.makedirs(os.path.dirname(target_pathname), exist_ok=True)
            if simulate_links:
                print(f"Simulating mirrored file: {relative_pathname}")
                pathlib.Path(target_pathname).touch()
            else:
                print(f"Mirroring file: {relative_pathname}")
                os.symlink(source_pathname, target_pathname)
        else:
            raise Exception(f"Source file {source_pathname} does not exist")


def add_dataset_distribution_resources(content_directory: str, rocrate: dict, rocrate_dataset: dict):
    """
    Crawls the files and folders in content_directory, ignoring the immediate
    child directory 'dataset', and finds all files that should be registered
    as RO-Crate File entities (excluding data files) and ignoring any existing
    ro-crate-metadata.json file (though shouldn't exist yet).
    """

    if not os.path.isdir(content_directory):
        raise Exception(f"No such content directory: {content_directory}")

    content_directory = os.path.abspath(content_directory)

    for root, dirs, files in os.walk(content_directory):

        relative_root = os.path.relpath(root, content_directory)

        # Check if we are at the top level (relative_root == '.') and
        # if 'data' is one of the directories to visit.
        if relative_root == '.' and 'dataset' in dirs:
            # os.walk modifies 'dirs' in place. Removing 'dataset' here prevents
            # os.walk from descending into the 'dataset' directory tree.
            dirs.remove('dataset')

        for filename in files:

            # Construct the RO-Crate relative path ID
            relative_pathname = os.path.join(relative_root, filename)

            # Use forward slashes (required by RO-Crate/JSON-LD, portable)
            relative_pathname = relative_pathname.replace(os.path.sep, '/')

            # Strip the leading './' if present (only happens for files in the root)
            if relative_pathname.startswith('./'):
                relative_pathname = relative_pathname[2:]

            # Exclude empty strings
            if not relative_pathname:
                continue

            print(f"Generating checksum for dataset share file {relative_pathname}")

            csum_result = subprocess.run(
                ["sha256sum", relative_pathname],
                cwd=content_directory,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
            )

            checksum, _ = csum_result.stdout.strip().split(maxsplit=1)
            size = os.path.getsize(os.path.join(root, filename))

            id = url_escape_rocrate_id(relative_pathname)

            ro_file = {
                "@id": id,
                "@type": "File",
                "name": relative_pathname,
                "contentSize": str(size),
                "sha256": checksum.replace("sha256:", "")
            }
            if relative_pathname.startswith("utilities/"):
                ro_file["description"] = "This utility file is not part of the originally published dataset, but is provided as part of the dataset distribution to facilitate utilization of the published dataset content. See the documentation provided within the utility file itself for details."
                ro_file["license"] = { "@id": "https://www.gnu.org/licenses/agpl-3.0.html" }
            elif relative_pathname in [ "ro-crate-preview.html", "README.html" ]:
                ro_file["description"] = "This documentation file is not part of the originally published dataset, but is provided as part of the dataset distribution to facilitate utilization of the published dataset content."
                ro_file["license"] = { "@id": "https://creativecommons.org/publicdomain/zero/1.0/" }
            rocrate["@graph"].append(ro_file)
            rocrate_dataset["hasPart"].append({ "@id": id })

    rocrate["@graph"].append({
        "@id": "ro-crate-metadata.json.sha256",
        "@type": "File",
        "name": "ro-crate-metadata.json.sha256",
        "description": "Contains the unadorned SHA-256 checksum hash for verifying the integrity of the ro-crate-metadata.json file. This resource file is not part of the originally published dataset, but is provided as part of the dataset distribution to facilitate utilization of the published dataset content.",
        "encodingFormat": "text/plain",
        "license": { "@id": "https://creativecommons.org/publicdomain/zero/1.0/" }
    })
    rocrate_dataset["hasPart"].append({ "@id": "ro-crate-metadata.json.sha256" })


def extract_template_values_from_metax_dataset(dataset: dict) -> dict:
    """
    Return a dict of value strings to be injected into a template, derived from a Metax dataset.
    """
    values: dict = {
        "label_details": "Dataset&nbsp;Details",
        "label_identifier": "Identifier",
        "label_dataset_id": "Dataset&nbsp;Identifier",
        "label_description": "Description",
        "label_version": "Version",
        "label_published": "Published",
        "label_access": "Access",
        "label_license": "License",
        "label_keywords": "Keywords",
        "label_fields": "Fields&nbsp;of&nbsp;Science",
        "label_subject_headings": "Subject&nbsp;Headings",
        "label_catalog_publisher": "Catalog&nbsp;Publisher",
        "label_ministry_of_education": "Ministry of Education, Finland",
        "label_creators": "Creators",
        "label_contributors": "Contributors",
        "label_publisher": "Publisher",
        "label_curator": "Curator",
        "label_rights_holder": "Rights&nbsp;Holder",
        "label_files": "Files",
        "label_files_none": "No file information available",
        "label_metadata_owner": "Metadata&nbsp;Owner",
        "label_total_files": "Total&nbsp;Files",
        "label_total_size": "Total&nbsp;Size",
        "label_temporal_coverage": "Temporal&nbsp;Coverage",
        "label_spatial_coverage": "Spatial&nbsp;Coverage"
    }

    # Extract id, title, description, and publication details
    dataset_id = dataset.get("id", "")
    title_obj = dataset.get("title", {})
    if isinstance(title_obj, dict):
        title = title_obj.get("en") or next(iter(title_obj.values()), "Untitled dataset")
    else:
        title = str(title_obj or "Untitled dataset")
    desc_obj = dataset.get("description") or {}
    description = desc_obj.get("en") or ""
    pid = dataset.get("persistent_identifier", "") or dataset.get("id", "")
    version = dataset.get("version") or ""
    if not version and isinstance(dataset.get("dataset_versions"), list) and dataset["dataset_versions"]:
        version = dataset["dataset_versions"][0].get("version", version)
    published = convert_iso_timestamp_to_date(dataset.get("issued") or dataset.get("created"))

    # Extract access rights
    access_rights = dataset.get("access_rights", {})
    access_type = access_rights.get("access_type", {})
    access_rights_url = access_type.get("url")
    access_rights_label = get_pref_label(access_type.get("pref_label")) or access_rights_url or "Unknown"
    if access_rights_url:
        access_rights_snippet = f'<a href="{access_rights_url}" target="_blank">{access_rights_label}</a>'
    else:
        access_rights_snippet = {access_rights_label}

    # Extract license(s)
    licenses = []
    license_urls = []
    for license in access_rights.get("license", []):
        url = license.get("url")
        if url:
            url = FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS.get(url, {}).get("url", url)
            license_urls.append(url)
        license_details = {
            "name": get_pref_label(license.get("pref_label")) or license.get("url") or None,
            "url": url
        }
        purge_none_values(license_details)
        if license_details:
            licenses.append(license_details)
    license_snippet = ""
    if licenses:
        first = True
        for license in licenses:
            name = license.get("name")
            url = license.get("url")
            if name:
                if not first:
                    license_snippet += ", "
                if url:
                    license_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    license_snippet += name
                first = False
    else:
        license_snippet = "Unknown"

    # Extract metadata owner
    metadata_owner_obj = dataset.get("metadata_owner") or {}
    metadata_owner = metadata_owner_obj.get("organization") or metadata_owner_obj.get("admin_organization") or "Unknown"

    # Extract actors
    creators = []
    contributors = []
    publishers = []
    curators = []
    holders = []
    for actor in dataset.get("actors", []):
        person = actor.get("person")
        org = actor.get("organization")
        if person:
            person_details = {
                "name": person.get("name"),
                "url": person.get("external_identifier")
            }
            if org:
                org_details = {
                    "name": get_pref_label(org.get("pref_label")) or org.get("url") or None,
                    "url": org.get("url")
                }
                purge_none_values(org_details)
                if org_details:
                    person_details["organization"] = org_details
            purge_none_values(person_details)
            if person_details:
                roles = actor["roles"]
                if "creator" in roles:
                    creators.append(person_details)
                if "contributor" in roles:
                    contributors.append(person_details)
                if "publisher" in roles:
                    publishers.append(person_details)
                if "curator" in roles:
                    curators.append(person_details)
                if "rights_holder" in roles:
                    holders.append(person_details)
    creators_snippet = ""
    contributors_snippet = ""
    publishers_snippet = ""
    curators_snippet = ""
    holders_snippet = ""
    if creators:
        first = True
        for creator in creators:
            name = creator.get("name")
            url = creator.get("url")
            if name:
                if not first:
                    creators_snippet += ", "
                if url:
                    creators_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    creators_snippet += name
                first = False
    if contributors:
        first = True
        for contributor in contributors:
            name = contributor.get("name")
            url = contributor.get("url")
            if name:
                if not first:
                    contributors_snippet += ", "
                if url:
                    contributors_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    contributors_snippet += name
                first = False
    if publishers:
        first = True
        for publisher in publishers:
            name = publisher.get("name")
            url = publisher.get("url")
            if name:
                if not first:
                    publishers_snippet += ", "
                if url:
                    publishers_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    publishers_snippet += name
                first = False
    if curators:
        first = True
        for curator in curators:
            name = curator.get("name")
            url = curator.get("url")
            if name:
                if not first:
                    curators_snippet += ", "
                if url:
                    curators_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    curators_snippet += name
                first = False
    if holders:
        first = True
        for holder in holders:
            name = holder.get("name")
            url = holder.get("url")
            if name:
                if not first:
                    holders_snippet += ", "
                if url:
                    holders_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    holders_snippet += name
                first = False

    # Extract fileset info
    fs = dataset.get("fileset")
    if fs:
        total_files = fs.get("total_files_count")
        total_size = convert_bytes_to_human_friendly_string(fs.get("total_files_size", 0))
    else:
        total_files = None
        total_size = None

    # Extract fields of science
    fields = []
    for field in dataset.get("field_of_science", []):
        details = {
            "name": get_pref_label(field.get("pref_label")) or field.get("url") or None,
            "url": field.get("url")
        }
        purge_none_values(details)
        if details:
            fields.append(details)
    fields_snippet = ""
    if fields:
        first = True
        for field in fields:
            name = field.get("name")
            url = field.get("url")
            if name:
                if not first:
                    fields_snippet += ", "
                if url:
                    fields_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    fields_snippet += name
                first = False

    # Extract subjects
    subjects = []
    for theme in dataset.get("theme", []):
        details = {
            "name": get_pref_label(theme.get("pref_label")) or theme.get("url") or None,
            "url": theme.get("url")
        }
        purge_none_values(details)
        if details:
            subjects.append(details)
    subjects_snippet = ""
    if subjects:
        first = True
        for subject in subjects:
            name = subject.get("name")
            url = subject.get("url")
            if name:
                if not first:
                    subjects_snippet += ", "
                if url:
                    subjects_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    subjects_snippet += name
                first = False

    # Extract keywords
    keywords_snippet = ""
    keywords = []
    for keyword in dataset.get("keyword") or []:
        parts = [p.strip() for p in str(keyword).split(";") if p.strip()]
        if parts:
            keywords.extend(parts)
        else:
            keywords.append(keyword)
    if keywords:
        keywords_snippet = ", ".join(keywords)

    # Extract temporal coverage
    periods = []
    for temporal in dataset.get("temporal", []):
        start = temporal.get("start_date")
        if start:
            end = temporal.get("end_date", "..")
            periods.append(f"{start}/{end}")
    temporal_coverage_snippet = ""
    if periods:
        first = True
        for period in periods:
            if not first:
                temporal_coverage_snippet += ", "
            temporal_coverage_snippet += period
            first = False

    # Extract spatial coverage
    locations = []
    for spatial in dataset.get("spatial", []):
        ref = spatial.get("reference", {})
        details = {
            "name": get_pref_label(ref.get("pref_label")) or spatial.get("geographic_name") or spatial.get("full_address") or None,
            "url": ref.get("url"),
            "wkt": spatial.get("custom_wkt")
        }
        purge_none_values(details)
        if details:
            locations.append(details)
    spatial_coverage_snippet = ""
    if locations:
        first = True
        for location in locations:
            name = location.get("name")
            url = location.get("url")
            if name:
                if not first:
                    spatial_coverage_snippet += ", "
                if url:
                    spatial_coverage_snippet += f'<a href="{url}" target="_blank">{name}</a>'
                else:
                    spatial_coverage_snippet += name
                first = False
    if locations and spatial_coverage_snippet == "":
        spatial_coverage_snippet = "(see ro-crate-metadata.json)"

    # Determine URLs to use for FDO record citations and redirections

    download_host = get_required_env_var("DOWNLOAD_HOST")
    domain = get_service_domain(download_host)
    etsin_host = f"etsin.{domain}"

    metadata_url = f"https://{download_host}/api/metadata/{dataset_id}"
    canonical_url = f"https://{etsin_host}/dataset/{dataset_id}"

    if pid.startswith("doi:"):
        citation_url = f"https://doi.org/{pid[4:]}"
    elif pid.startswith("urn:nbn:fi:"):
        citation_url = f"https://urn.fi/{pid}"
    else:
        citation_url = canonical_url

    # Extend the initial 'label_' values with dataset derived values
    values.update({
        "id": dataset_id,
        "pid": pid,
        "citation_url": citation_url,
        "canonical_url": canonical_url,
        "metadata_url": metadata_url,
        "title": title,
        "description": description,
        "version": version,
        "published": published,
        "access_rights": access_rights_snippet,
        "metadata_owner": metadata_owner,
        "total_files": total_files,
        "total_size": total_size,
        "licenses": license_snippet,
        "license_urls": license_urls,
        "creators": creators_snippet,
        "publishers": publishers_snippet,
        "curators": curators_snippet,
        "contributors": contributors_snippet,
        "holders": holders_snippet,
        "keywords": keywords_snippet,
        "fields": fields_snippet,
        "subjects": subjects_snippet,
        "temporal_coverage": temporal_coverage_snippet,
        "spatial_coverage": spatial_coverage_snippet,
        "current_year": datetime.now(timezone.utc).year
    })

    return values


def serialize_json(object) -> str:
    """
        Produce an RFC-8785 compliant canonical JSON serialization, except using indentation
        of 4 spaces, which makes the serialization much more user-friendly while still providing
        a consistent (albeit slightly non-standard) canonical form.
    """
    if object is None:
        return ""
    return json.dumps(json.loads(canonicalize(object).decode("utf-8")), indent=4, ensure_ascii=False)


def create_file_from_template(values: dict, target_pathname: str, template_pathname: str):
    if not target_pathname:
        raise Exception(f"Target pathname missing")
    if not os.path.exists(template_pathname):
        raise Exception(f"Template file {template_pathname} does not exist")
    template_dir = os.path.dirname(os.path.abspath(template_pathname))
    template_file = os.path.basename(template_pathname)
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html"]),
        undefined=StrictUndefined
    )
    template = env.get_template(template_file)
    print(f"Generating {target_pathname} ...")
    content = template.render(values)
    create_output_file(target_pathname, content)


def create_output_file(target_pathname: str, content: str):
    if not target_pathname:
        raise Exception(f"Target pathname missing")
    if content is None:
        raise Exception(f"Content missing")
    os.makedirs(os.path.dirname(target_pathname), exist_ok=True)
    with open(target_pathname, 'w', encoding='utf-8') as f:
        if content:
           if not content.endswith('\n'):
                content += '\n'
           f.write(content)
        else:
            f.write("")


def link_shared_file(target_pathname: str, source_pathname: str):
    os.makedirs(os.path.dirname(target_pathname), exist_ok=True)
    if not os.path.exists(source_pathname):
        raise Exception(f"Shared file {source_pathname} does not exist")
    # Remove any existing link
    if os.path.islink(target_pathname):
        os.remove(target_pathname)
    os.symlink(source_pathname, target_pathname)


def fix_permissions(pathname: str):
    """
    Recursively set ownership and permissions under pathname
    - Owner: download
    - Group: apache
    - Permissions:
        Directories: u+rwx, g+rx, o-rwx  (750)
        Files:       u+rw,  g+r,  o-rwx  (640)
    If pathname is a file, apply only to that file, else set
    ownership and permissions recursively.
    """
    uid = pwd.getpwnam("download").pw_uid
    gid = grp.getgrnam("apache").gr_gid

    if os.path.isfile(pathname):
        try:
            os.chown(pathname, uid, gid)
            os.chmod(pathname, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP)
        except Exception as e:
            print(f"Warning: could not update file {pathname}: {e}")
        return

    for dirpath, dirnames, filenames in os.walk(pathname):
        # Fix directory itself
        try:
            os.chown(dirpath, uid, gid)

            # Grant group write (2770) ONLY to .webdav_sessions directories
            if os.path.basename(dirpath) == ".webdav_sessions":
                os.chmod(dirpath, 0o2770)
            else:
                os.chmod(dirpath, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP)

        except Exception as e:
            print(f"Warning: could not update directory {dirpath}: {e}")

        # Fix file children
        for name in filenames:
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                continue
            try:
                os.chown(path, uid, gid)
                os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP)
            except Exception as e:
                print(f"Warning: could not update file {path}: {e}")


def convert_detached_rocrate_to_attached_rocrate(detached_rocrate: dict) -> tuple[dict, dict]:
    """
    Create an attached RO-Crate from a detached RO-Crate

    Args:
        detached_rocrate (dict): Detached RO-Crate

    Returns:
        dict, dict: Tuple of RO-Crate object and dataset object as Python dictionaries
    """

    # The attached RO-Crate is structured by organizing all dataset content files into a 'dataset/'
    # subdirectory which is defined as a part of the attached dataset and equated with the originally
    # published dataset. The detached dataset and attached dataset RO-Crates are both representations
    # of the published dataset, with slightly different characteristics. The attached dataset RO-Crate
    # will include metadata, documentation, and validation utility files which are part of the dataset
    # distribution representation but are not part of the originally published dataset.
    #
    # The Schema.org 'isBasedOn' property is used to indicate that the attached dataset RO-Crate is
    # derived from the published dataset, which is more conservatively represented by the detached
    # dataset RO-Crate.  The attached dataset RO-Crate is a perfect superset of the detached dataset
    # RO-Crate, containing all metadata and files defined in the detached dataset RO-Crate plus a
    # number of essential distribution-related files. Both attached and detached dataset RO-Crate constitute
    # compatible and faithful representations of the same published dataset.
    #
    # The OWL 'sameAs' property is used to equate each file within the dataset distribution to its
    # canonical identity as defined in the detached dataset RO-Crate. 

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    attached_rocrate = copy.deepcopy(detached_rocrate)

    attached_rocrate["@context"].append({
        "sameAs": {
            "@id": "http://www.w3.org/2002/07/owl#sameAs",
            "@type": "@id"
          }
    })

    file_map = {}

    graph = attached_rocrate["@graph"]

    for object in graph:

        object_id = object["@id"]
        object_type = object["@type"]

        if object_id.endswith("-ro-crate-metadata.json"):
            object_id = "ro-crate-metadata.json"
            object["@id"] = object_id

        if object_id == "ro-crate-metadata.json":
            object["about"]["@id"] = "./"
            object["description"] = "RO-Crate Metadata File Descriptor (Fairdata Dataset Distribution). This resource file is not part of the originally published dataset, but is provided as part of the dataset distribution to facilitate utilization of the published dataset content."
            object["conformsTo"] = [
                { "@id": "https://w3id.org/ro/crate/1.2" },
                { "@id": f"https://download.fairdata.fi/profiles/FairdataDatasetDistribution/{FAIRDATA_PROFILE_VERSION}" },
                { "@id": f"https://download.fairdata.fi/profiles/Manifest/{FAIRDATA_PROFILE_VERSION}" }
            ]
            object["dateCreated"] = timestamp
            object["name"] = object_id
            # Even though the dataset distribution is itself a Dataset, we emphasize that the main entity being
            # provided is the published dataset content located in the dataset/ subdirectory
            object["mainEntity"] = { "@id": "dataset/" }
            # The attached dataset distribution is created/owned/published by CSC
            object["author"] = { "@id": "https://ror.org/04m8m1253" },          # CSC
            object["copyrightHolder"] = { "@id": "https://ror.org/04m8m1253" }, # CSC
            object["publisher"] = { "@id": "https://ror.org/04m8m1253" },       # CSC
        elif object_type == "Dataset":
            detached_dataset = object
            dataset_identifier = object_id
            object["@id"] = "dataset/"
        elif object_type == "File":
            pathname = object_id.split("#")[-1]
            distribution_id = f"dataset/{pathname}"
            if object.get("contentSize") is None:
                raise Exception(f"The file {distribution_id} does not have a content size defined")
            if object.get("sha256") is None:
                raise Exception(f"The file {distribution_id} does not have a checksum defined")
            object["@id"] = distribution_id
            object["identifier"] = object_id
            object["sameAs"] = object_id
            file_map[object_id] = distribution_id

    for part in detached_dataset["hasPart"]:
        new_file_id = file_map.get(part["@id"])
        if new_file_id:
             part["@id"] = new_file_id

    attached_dataset = {
        "@id": "./",
        "@type": "Dataset",
        "name": f"{detached_dataset["name"]} (Fairdata Dataset Distribution)",
        "description": f"{detached_dataset["description"]}\n\n(Includes dataset distribution resources which are not part of the originally published dataset)",
        "dateCreated": timestamp,
        "datePublished": timestamp[:10],
        "url": detached_dataset["url"],
        "isBasedOn": { "@id": dataset_identifier },
        "author": { "@id": "https://ror.org/04m8m1253" },         # CSC
        "copyrightHolder": { "@id": "https://ror.org/04m8m1253" }, # CSC
        "publisher": { "@id": "https://ror.org/04m8m1253" },       # CSC
        "license": { "@id": "https://creativecommons.org/licenses/by/4.0/" },
        "hasPart": [{ "@id": "dataset/" }]
    }

    graph.append(attached_dataset)

    graph.append({
        "@id": "https://www.gnu.org/licenses/agpl-3.0.html",
        "@type": "CreativeWork",
        "name": "GNU Affero General Public License v3.0 or later",
        "describedby": "https://spdx.org/licenses/AGPL-3.0-or-later.jsonld",
        "identifier": "https://www.gnu.org/licenses/agpl-3.0.html",
        "url": "https://www.gnu.org/licenses/agpl-3.0.html"
    })

    graph.append({
        "@id": f"https://download.fairdata.fi/profiles/FairdataDatasetDistribution/{FAIRDATA_PROFILE_VERSION}",
        "@type": "Profile",
        "name": f"Fairdata Dataset Distribution RO-Crate Profile (v{FAIRDATA_PROFILE_VERSION})",
        "description": "Profile defining a Fairdata Dataset Distribution (attached dataset) Research Object Crate",
        "describedby": f"https://download.fairdata.fi/profiles/FairdataDatasetDistribution/{FAIRDATA_PROFILE_VERSION}/ro-crate-metadata.json"
    })

    purge_empty_values(attached_rocrate)
    collapse_singleton_lists(attached_rocrate)

    return attached_rocrate, attached_dataset


def build_resourcesync_xml(resources, capability, output_path, is_change=False):
    root = ET.Element(f"{{{SITEMAP_NS}}}urlset")

    rs_md = ET.SubElement(root, f"{{{RS_NS}}}md")
    rs_md.set("capability", capability)
    rs_md.set("at", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    for res in resources:
        url_node = ET.SubElement(root, f"{{{SITEMAP_NS}}}url")

        loc = ET.SubElement(url_node, f"{{{SITEMAP_NS}}}loc")
        loc.text = res["landing"]

        lastmod = ET.SubElement(url_node, f"{{{SITEMAP_NS}}}lastmod")
        lastmod.text = res["lastmod"]

        meta_ln = ET.SubElement(url_node, f"{{{RS_NS}}}ln")
        meta_ln.set("rel", "describedby")
        meta_ln.set("href", res["metadata"])
        meta_ln.set("type", "application/ld+json")

        alt_ln = ET.SubElement(url_node, f"{{{RS_NS}}}ln")
        alt_ln.set("rel", "alternate")
        alt_ln.set("href", res["preview"])
        alt_ln.set("type", "text/html")

        if is_change:
            res_md = ET.SubElement(url_node, f"{{{RS_NS}}}md")
            res_md.set("change", res.get("change", "updated"))

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ", level=0)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def build_traditional_sitemap_xml(resources, output_path):

    root = ET.Element(f"{{{SITEMAP_NS}}}urlset")

    for res in resources:
        url_node = ET.SubElement(root, f"{{{SITEMAP_NS}}}url")

        # General bots only care about the human-readable Landing Page
        loc = ET.SubElement(url_node, f"{{{SITEMAP_NS}}}loc")
        loc.text = res["preview"]

        lastmod = ET.SubElement(url_node, f"{{{SITEMAP_NS}}}lastmod")
        lastmod.text = res["lastmod"]

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def generate_manifests():

    # 1. Setup config from environment
    cache_dir = os.getenv("DOWNLOAD_CACHE_DIR")
    if not cache_dir:
        print("Error: DOWNLOAD_CACHE_DIR environment variable not set.")
        return

    dataset_shares_root = os.path.join(cache_dir, "dataset-shares")
    if not os.path.exists(dataset_shares_root):
        print(f"Error: Directory not found: {dataset_shares_root}")
        return

    download_host = os.getenv("DOWNLOAD_HOST")
    if not download_host:
        print("Error: DOWNLOAD_HOST environment variable not set.")
        return

    etsin_host = f"etsin.{get_service_domain(download_host)}"

    # Configuration for EOSC-ready endpoints
    ETSIN_BASE = f"https://{etsin_host}/dataset/"
    PREVIEW_BASE = f"https://{download_host}/api/preview/"
    METADATA_BASE = f"https://{download_host}/api/metadata/"

    # Namespaces
    #rs_ns = "http://www.openarchives.org/rs/terms/"
    #sitemap_ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    #ET.register_namespace('', sitemap_ns)
    #ET.register_namespace('rs', rs_ns)

    # 2. Collect resources via "brute force" crawl
    resources = []
    for filename in os.listdir(dataset_shares_root):
        if filename.endswith("-ro-crate-metadata.json"):
            dataset_id = filename.removesuffix("-ro-crate-metadata.json")
            full_path = os.path.join(dataset_shares_root, filename)
            checksum_path = f"{full_path}.sha256"
            if not os.path.exists(checksum_path):
                print(f"Skipping {dataset_id}: checksum file missing: {checksum_path}")
                continue
            else:
                print(f"Processing {dataset_id}")
            # Get last modified time in ISO 8601 UTC
            mtime = os.path.getmtime(full_path)
            lastmod = datetime.fromtimestamp(mtime, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            resources.append({
                "landing": f"{ETSIN_BASE}{dataset_id}",
                "preview": f"{PREVIEW_BASE}{dataset_id}",
                "metadata": f"{METADATA_BASE}{dataset_id}",
                "lastmod": lastmod
            })

    manifests_dir = os.path.join(cache_dir, "manifests")

    # Ensure manifests directory exists
    os.makedirs(manifests_dir, exist_ok=True)

    # 3. Build resourcelist.xml
    build_resourcesync_xml(resources, "resourcelist", os.path.join(manifests_dir, "resourcelist.xml"))

    # 4. Build changelist.xml (Using 'created' as default for brute force)
    build_resourcesync_xml(resources, "changelist", os.path.join(manifests_dir, "changelist.xml"), is_change=True)

    # 5. Build traditional sitemap.xml
    build_traditional_sitemap_xml(resources, os.path.join(manifests_dir, "sitemap.xml"))

    count = len(resources)
    print(f"Processed {count} datasets. Done.")
    logger.info(f"Generated manifests for {count} datasets")


def validate_rocrate(pathname: str, detached: bool = False, full: bool = False) -> Any:
    """
    Validates an RO-Crate metadata JSON or directory using roc-validator and ensures compatibility with the rocrate library

    Args:

    pathname:  Path to the RO-Crate directory or ro-crate-metadata.json file
    detached:  If True, performs metadata-only validation (skips disk file verification)
    full:      If True, validates the complete graph. If False, prunes all File entities and clears
               all Dataset 'hasPart' arrays for fast in-memory validation of dataset metadata only

    Returns: ValidationResult object from roc-validator
    """

    try:

        if not os.path.exists(pathname):
            raise Exception(f"Dataset RO-Crate {pathname} does not exist")

        cache_path = pathlib.Path("/var/cache/fairdata-download-v3/rocrate-validator/http_cache")
        temp_dir = None

        print(f"Validate RO-Crate: pathname: {pathname}")
        print(f"Validate RO-Crate: detached: {detached}")
        print(f"Validate RO-Crate: full:     {full}")

        # 1. Fast Mode (full=False): Prune in-memory graph
        if not full:

            temp_dir = os.path.join("/var/tmp", f"rocrate-{uuid.uuid4().hex[:8]}")
            print(f"Validate RO-Crate: temp dir: {temp_dir}")

            with open(pathname, "r", encoding="utf-8") as f:
                metadata_dict: dict[str, Any] = json.load(f)

            graph: list[dict[str, Any]] = metadata_dict.get("@graph", [])
            pruned_graph: list[dict[str, Any]] = []

            print(f"Validate RO-Crate: complete: {len(graph)} objects")

            for entity in graph:
                entity_id: str = entity.get("@id", "")
                entity_type: str | list[str] = entity.get("@type", "")

                # Normalize type checking to handle string or list of types
                types = [entity_type] if isinstance(entity_type, str) else entity_type

                # Keep entity if it is NOT a File, or if it is specifically the metadata descriptor file
                is_file = "File" in types
                is_metadata_descriptor = (entity_id == "ro-crate-metadata.json" or entity_id.endswith("-ro-crate-metadata.json"))

                # Clear 'hasPart' references on Dataset entities to break links to pruned files except for root attached datset
                if "hasPart" in entity:
                    if detached or entity_id != "./":
                        entity["hasPart"] = []

                if not is_file or is_metadata_descriptor:
                    pruned_graph.append(entity)

            metadata_dict["@graph"] = pruned_graph

            print(f"Validate RO-Crate: pruned:   {len(pruned_graph)} objects")

            basename = os.path.basename(pathname)
            temp_pathname = os.path.join(temp_dir, basename)
            create_output_file(temp_pathname, serialize_json(metadata_dict))
            print(f"Validate RO-Crate: tempfile: {temp_pathname}")

            if not detached:
                os.makedirs(f"{temp_dir}/dataset", exist_ok=True)

            target_uri = temp_pathname if detached else temp_dir

        # 2. Full Mode (full=True): Validate direct detached dataset metadata file or attached dataset directory
        else:
            target_uri = pathname if detached else os.path.dirname(pathname)

        print("Validate RO-Crate: Verify ROCrate library compatibility")
        ROCrate(target_uri)

        settings = services.ValidationSettings(
            rocrate_uri=target_uri,
            metadata_only=detached,
            profile_identifier="ro-crate-1.2",
            cache_path=cache_path,
            requirement_severity=models.Severity.REQUIRED,
        )

        return services.validate(settings)

    finally:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


def generate_dataset_share(dataset_id: str, force: bool = False, update: bool = False):

    appsupport_root = get_required_env_var("APPSUPPORT_ROOT")
    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    dataset_shares_root = os.path.join(download_cache_root, "dataset-shares")
    ida_data_root = get_required_env_var("IDA_DATA_ROOT")
    full_rocrate_validation = os.environ.get("FULL_ROCRATE_VALIDATION", "false") == "true"

    if not os.path.exists(download_cache_root):
        raise Exception(f"Download cache root directory {download_cache_root} does not exist")

    if not os.path.exists(ida_data_root):
        raise Exception(f"IDA data root directory {ida_data_root} does not exist")

    if not os.path.exists(dataset_shares_root):
        os.makedirs(dataset_shares_root, exist_ok=True)
        fix_permissions(dataset_shares_root)

    dataset_share_root = f"{download_cache_root}/dataset-shares/{dataset_id}"

    # Only allow update if share exists
    if (
        update
        and not os.path.exists(dataset_share_root)
    ):
        raise Exception(f"Dataset share {dataset_id} does not exist")

    # If the dataset share exists and not force or update, stop
    if (
        not force
        and not update
        and (
            os.path.exists(f"{dataset_share_root}-ro-crate-metadata.json")
            or os.path.exists(dataset_share_root)
        )
    ):
        raise Exception(f"Dataset share for dataset {dataset_id} already exists")

    # Disable any existing dataset share by removing the RO-Crate metadata chcksum files (if present) so the
    # dataset share cannot be accesed during the regeneration or update, and new access must be requested to
    # the regenerated or updated dataset share once again ready

    if (os.path.exists(f"{dataset_share_root}-ro-crate-metadata.json") or os.path.exists(dataset_share_root)):
        revoke_all_temporary_dataset_share_access(dataset_id)
        if os.path.exists(dataset_share_root):
            os.chmod(dataset_share_root, 0o770)
        for metadata_checksum_file in [
            f"{dataset_share_root}-ro-crate-metadata.json.sha256",
            f"{dataset_share_root}/ro-crate-metadata.json.sha256"
        ]:
            if os.path.exists(metadata_checksum_file):
                os.chmod(metadata_checksum_file, 0o660)
                os.remove(metadata_checksum_file)

        if force:
            flush_dataset_share(dataset_id)

    print("Verifying dataset exists and is actively published ...")

    metax_dataset = fetch_metax_dataset(dataset_id)
    dataset_is_cumulative = metax_dataset.get("cumulative_state", 0) != 0
    generated = new_timestamp()
    download_host = get_required_env_var('DOWNLOAD_HOST')
    domain = get_service_domain(download_host)

    template_values = extract_template_values_from_metax_dataset(metax_dataset)
    template_values['generated'] = generated
    template_values['download_host'] = download_host

    if metax_dataset.get("state") != "published":
        raise Exception("The specified dataset is not published")

    fileset = metax_dataset.get("fileset")
    show_file_metadata = metax_dataset.get("access_rights", {}).get("show_file_metadata", True)

    if fileset:
        print("Retrieving dataset file metadata ...")
        dataset_files = fetch_metax_dataset_files(dataset_id)
        filecount = len(dataset_files)
        print(f"Dataset file count: {filecount}")
    else:
        dataset_files = []
        filecount = 0
        print("The specified dataset does not have any files defined in Metax")

    # The detached dataset RO-Crate metadata and checksum are generated for all published datasets,
    # regardless whether they have any files explicitly defined or whether stored in IDA. Metax and
    # Etsin link to / retrieve detached RO-Crates cached by the download service, so that all RO-Crate
    # related functionality is managed in one place.

    print(f"Generating detached dataset RO-Crate ...")
    try:
        detached_rocrate_with_files = convert_metax_to_detached_rocrate(metax_dataset, dataset_files, domain)
        if not show_file_metadata:
            detached_rocrate = sanitize_files_from_detached_rocrate(detached_rocrate_with_files)
        else:
            detached_rocrate = detached_rocrate_with_files
        create_output_file(f"{dataset_share_root}-ro-crate-metadata.json", serialize_json(detached_rocrate))
    except Exception as e:
        logging.error(f"Failed to generate detached RO-Crate for dataset {dataset_id}: {e}")
        raise e

    print(f"Validating detached RO-Crate ...")
    result = validate_rocrate(f"{dataset_share_root}-ro-crate-metadata.json", detached = True, full = full_rocrate_validation)
    if result and result.has_issues():
        messages = ""
        for issue in result.get_issues():
            message = f"Detected detached RO-Crate {issue.severity.name} issue with check \"{issue.check.identifier}\": {issue.message}"
            print(message, file=sys.stderr)
            messages += f"{message}\n"
        raise Exception(f"Detached RO-Crate {dataset_id} is invalid:\n{messages}")

    print(f"Generating detached dataset RO-Crate checksum ...")
    csum_result = subprocess.run(
        ["sha256sum", f"{dataset_share_root}-ro-crate-metadata.json"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    checksum, _ = csum_result.stdout.strip().split(maxsplit=1)
    create_output_file(f"{dataset_share_root}-ro-crate-metadata.json.sha256", checksum)

    print(f"Generating preview ...")
    preview_file = f"{dataset_share_root}/ro-crate-preview.html"
    if update and os.path.exists(preview_file):
        os.chmod(dataset_share_root, 0o770)
        os.chmod(preview_file, 0o660)
        os.remove(preview_file)
    create_file_from_template(template_values, preview_file, f"{appsupport_root}/lib/templates/ro-crate-preview.html")
    if update:
        fix_permissions(preview_file)
        os.chmod(preview_file, 0o440)
        os.chmod(dataset_share_root, 0o550)

    if fileset and fileset.get("storage_service") == "ida":

        project = fileset.get("csc_project")

        if not project:
            raise Exception("The specified dataset does not have a CSC project associated with it")

        print("Verifying project exists ...")

        frozen_area_root = f"{ida_data_root}/{PROJECT_USER_PREFIX}{project}/files/{project}"

        if filecount == 0:
            raise Exception("Failed to retrieve dataset file metadata from Metax")
        else:
            if not update or dataset_is_cumulative:
                print("Mirroring dataset files stored in IDA ...")
                if dataset_is_cumulative:
                    for root, dirs, _ in os.walk(dataset_share_root):
                        for d in dirs:
                            os.chmod(os.path.join(root, d), 0o770)
                mirror_dataset_files(dataset_id, dataset_files, frozen_area_root, dataset_share_root)

            if not update:
                print(f"Adding static resources ...")
                shutil.copy(f"{appsupport_root}/lib/static/README.html", f"{dataset_share_root}/README.html")
                shutil.copytree(f"{appsupport_root}/lib/static/utilities", f"{dataset_share_root}/utilities")
                dst_utilities = pathlib.Path(dataset_share_root) / "utilities"
                for entry in [dst_utilities, *dst_utilities.rglob("*")]:
                    if not entry.is_symlink():
                        os.utime(entry, None)

        print(f"Generating attached dataset RO-Crate ...")
        try:
            # If generation or validation fails, the dataset share won't be available for use, as no sentinel file will be created below
            attached_rocrate, attached_dataset = convert_detached_rocrate_to_attached_rocrate(detached_rocrate_with_files)
            attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
            attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"

            if update:
                os.chmod(dataset_share_root, 0o770)
                if os.path.exists(attached_metadata_file):
                    os.chmod(attached_metadata_file, 0o666)
                    os.remove(attached_metadata_file)
                if os.path.exists(attached_metadata_file_checksum):
                    os.chmod(attached_metadata_file_checksum, 0o666)
                    os.remove(attached_metadata_file_checksum)

            print(f"Adding distribution resources to attached RO-Crate ...")
            add_dataset_distribution_resources(f"{dataset_share_root}", attached_rocrate, attached_dataset)

            # Produce canonical alphanumeric ordering of hasPart and graph arrays, but keeping ro-crate-metadata.json
            # and the root Dataset objects at the start of the graph, to align better with common practice
            priority_order = ["ro-crate-metadata.json", "./", "dataset/"]
            def rocrate_sort_key(obj):
                # Give priority: 0 for metadata, 1 for dataset root, 2+ for everything else
                if obj["@id"] in priority_order:
                    return (priority_order.index(obj["@id"]), "")
                else:
                    return (2, obj["@id"])
            attached_rocrate["@graph"].sort(key=rocrate_sort_key)
            attached_dataset["hasPart"].sort(key=lambda x: x["@id"])
            create_output_file(attached_metadata_file, serialize_json(attached_rocrate))

            print(f"Validating attached RO-Crate ...")
            result = validate_rocrate(f"{dataset_share_root}/ro-crate-metadata.json", detached = False, full = full_rocrate_validation)
            if result and result.has_issues():
                messages = ""
                for issue in result.get_issues():
                    message = f"Detected attached RO-Crate {issue.severity.name} issue with check \"{issue.check.identifier}\": {issue.message}"
                    print(message, file=sys.stderr)
                    messages += f"{message}\n"
                raise Exception(f"Attached RO-Crate is invalid:\n{messages}")

        except Exception as e:
            logging.error(f"Failed to generate attached RO-Crate for dataset {dataset_id}: {e}")
            raise e

        # NOTE: the 'ro-crate-metadata.json.sha256' checksum file is the very last file added to the dataset share and is used
        # as a sentinel file, indicating that the dataset share generation is complete and ready for consumption by users.
        print(f"Generating attached dataset RO-Crate checksum ...")

        csum_result = subprocess.run(
            ["sha256sum", "ro-crate-metadata.json"],
            cwd=dataset_share_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        checksum, _ = csum_result.stdout.strip().split(maxsplit=1)
        create_output_file(f"{dataset_share_root}/ro-crate-metadata.json.sha256", checksum)

        if update:
            fix_permissions(attached_metadata_file)
            fix_permissions(attached_metadata_file_checksum)
            os.chmod(attached_metadata_file, 0o440)
            os.chmod(attached_metadata_file_checksum, 0o440)
            os.chmod(dataset_share_root, 0o550)

    else:

        msg = "The specified dataset does not have its files stored in IDA (no attached dataset RO-Crate generated)"
        print(f"{msg}")
        logger.info(msg)

    if not update or dataset_is_cumulative:
        print(f"Fixing distribution permissions ...")
        fix_permissions(dataset_share_root)
        make_read_only(dataset_share_root)

    print(f"Dataset share: {dataset_share_root}")
    msg = f"Generated dataset share: {dataset_id}"
    if force:
        msg = f"{msg} (forced)"
    logger.info(msg)


def flush_dataset_share(dataset_id: str) -> None:
    """Flush a specific dataset share from the cache"""

    if not dataset_id:
        raise ValueError("A dataset_id value must be specified.")

    print(f"Revoking all temporary dataset share access for dataset {dataset_id}")
    revoke_all_temporary_dataset_share_access(dataset_id)

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    share_root = os.path.join(download_cache_root, "dataset-shares", dataset_id)
    metadata_json_path = f"{share_root}-ro-crate-metadata.json"
    metadata_json_checksum_path = f"{metadata_json_path}.sha256"
    metadata_json_pruned_path = f"{metadata_json_path}_PRUNED"
    metadata_json_disabled_path = f"{metadata_json_path}.sha256_DISABLED"
    validation_errors_path = f"{share_root}-VALIDATON_ERRORS"

    print(f"Flushing dataset share {share_root}")

    if os.path.isfile(metadata_json_path):
        try:
            os.remove(metadata_json_path)
        except Exception as e:
            raise Exception(f"Failed to flush dataset share detached RO-Crate metadata file for {dataset_id}: {e}")

    if os.path.isfile(metadata_json_checksum_path):
        try:
            os.remove(metadata_json_checksum_path)
        except Exception as e:
            raise Exception(f"Failed to flush dataset share detached RO-Crate metadata checksum file for {dataset_id}: {e}")

    if os.path.isfile(metadata_json_disabled_path):
        try:
            os.remove(metadata_json_disabled_path)
        except Exception as e:
            raise Exception(f"Failed to flush dataset share detached RO-Crate metadata disabled checksum file for {dataset_id}: {e}")

    if os.path.isfile(metadata_json_pruned_path):
        try:
            os.remove(metadata_json_pruned_path)
        except Exception as e:
            raise Exception(f"Failed to flush dataset share detached RO-Crate metadata pruned file for {dataset_id}: {e}")

    if os.path.isfile(validation_errors_path):
        try:
            os.remove(validation_errors_path)
        except Exception as e:
            raise Exception(f"Failed to flush dataset share validation errors file for {dataset_id}: {e}")

    if os.path.isdir(share_root):
        try:
            make_read_write(share_root)
        except Exception as e:
            raise Exception(f"Failed to make dataset share writable for {dataset_id}: {e}")

        try:
            shutil.rmtree(share_root)
        except Exception as e:
            raise Exception(f"Failed to flush dataset share for {dataset_id}: {e}")

    logger.info(f"Flushed dataset share: {dataset_id}")


def flush_all_dataset_shares_OLD() -> None:
    """
    Flush all dataset shares and temporary dataset share access from the cache entirely
    """

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    dataset_shares_root = os.path.join(download_cache_root, "dataset-shares")

    if not os.path.isdir(dataset_shares_root):
        raise Exception("No dataset shares folder found")
    else:
        for entry in os.listdir(dataset_shares_root):
            entry_path = os.path.join(dataset_shares_root, entry)
            if os.path.isdir(entry_path):
                dataset_id = entry
                try:
                    flush_dataset_share(dataset_id)
                except Exception as e:
                    # Ignore individual flush errors and continue, but log error
                    msg = f"Error: Failed to flush dataset share {dataset_id}: {e}"
                    print(msg, file=sys.stderr)
                    logger.error(msg)

    generate_manifests()


def flush_all_dataset_shares() -> None:
    """Flush all dataset shares and temporary dataset share access from the cache entirely"""

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
    dataset_shares_root = os.path.join(download_cache_root, "dataset-shares")

    if not os.path.isdir(dataset_shares_root):
        raise Exception("No dataset shares folder found")

    dataset_ids = set()

    for child in os.listdir(dataset_shares_root):
        child_path = os.path.join(dataset_shares_root, child)
        if os.path.isdir(child_path):
            # dataset share directory
            dataset_ids.add(child)
        elif os.path.isfile(child_path):
            # detached dataset metadata (even if attached dataset share does not exist)
            if "-ro-crate-metadata.json" in child:
                dataset_id = re.sub(r"-ro-crate-metadata\.json.*$", "", child)
                dataset_ids.add(dataset_id)

    for dataset_id in dataset_ids:
        try:
            flush_dataset_share(dataset_id)
        except Exception as e:
            # Ignore individual flush errors and continue, but log error
            msg = f"Error: Failed to flush dataset share {dataset_id}: {e}"
            print(msg, file=sys.stderr)
            logger.error(msg)

    generate_manifests()


def normalize_metrics_event_pathname(pathname):
    """
    Takes a file system pathname and normalizes it into a single token acceptable as part of an event title
    """

    if not pathname or pathname == "":
        return "__"

    # remove initial/final whitespace
    token = pathname.strip()

    # remove initial/final forward slashes
    token = re.sub(r"^\/+", "", token)
    token = re.sub(r"\/+$", "", token)

    # map one or more characters other than word characters, digits, full stops, or forward slashes to single underscores
    token = re.sub(r"[^\w\d\.\/]+", "_", token)

    # merge multiple adjacent underscores to single underscores
    token = re.sub(r"_+", "_", token)

    # remove underscores adjacent to forward slashes
    token = re.sub(r"_*\/_*", "/", token)

    # map one or more adjacent forward slashes to double underscores
    token = re.sub(r"\/+", "__", token)

    # remove initial/final underscores
    token = re.sub(r"^_+", "", token)
    token = re.sub(r"_+$", "", token)

    # ensure non-null token
    if token == "":
        token = "__"

    return token


def publish_metrics_event(title):
    """
    Publish the specified event title to metrics.fairdata.fi
    """
    try:
        timestamp = new_timestamp()
        api = get_required_env_var("FDWE_API")
        token = get_required_env_var("FDWE_TOKEN")
        environment = os.getenv("ENVIRONMENT", "DEV")
        scope = urllib.parse.quote(title)
        timestamp_parameter = urllib.parse.quote(timestamp)
        url = f"{api}/report?token={token}&environment={environment}&service=DOWNLOAD&scope={scope}&timestamp={timestamp_parameter}"
        response = requests.post(url, verify=False)
        if response.status_code != 200:
            raise Exception(response.text)
        logger.debug(f"Published metrics event: {timestamp} {title}")
    except BaseException as error:
        logger.error(f"Failed to publish metrics event: {timestamp} {title}: {str(error)}")
