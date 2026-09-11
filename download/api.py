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
import os
import signal
import json
import base64
import logging
import anyio
from datetime import datetime, timedelta, timezone
from wsgiref.handlers import format_date_time
from fastapi import FastAPI, Request, Response, HTTPException, status, Depends, Path, Query
from fastapi.responses import RedirectResponse, PlainTextResponse, JSONResponse, HTMLResponse, FileResponse, StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from zipstream import ZipStream
from bs4 import BeautifulSoup
from json_canonical import canonicalize
from download.models import *
from download.core import *

if sys.version_info < (3, 12):
    raise ImportError("This implementation requires Python 3.12 or later.")


# === Ensure coverage details written on sighup, when coverage is being used ===

try:
    import coverage
    _cov = coverage.Coverage.current()
except ImportError:
    _cov = None

def save_coverage(signum, frame):
    if _cov:
        _cov.save()

if _cov:
    signal.signal(signal.SIGTERM, save_coverage)


# === Setup basic logging ===


logging.basicConfig(
    level=logging.DEBUG,
    format="download: **** [%(levelname)s] %(message)s",
)

logger = logging.getLogger("api")


# === Security (Bearer token) ===

security = HTTPBearer()

def require_bearer_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> bool:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing Authorization header")

    token = credentials.credentials.strip()
    trusted_token = os.getenv('TRUSTED_SERVICE_TOKEN')
    if not trusted_token:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Trusted token not configured")

    if token != trusted_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    return True


# === Initialize API ===


class CanonicalJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        if content is None:
            return b"null"
        return canonicalize(content).encode("utf-8")


class PrettyCanonicalJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        if content is None:
            return b"null\n"
        return (json.dumps(canonicalize(content), indent=4) + "\n").encode("utf-8")


class PrettyJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        if content is None:
            return b"null\n"
        return (json.dumps(content, indent=4) + "\n").encode("utf-8")


tags_metadata = [
    {"name": "Public"},
    {"name": "Restricted"},
    {"name": "Internal"},
]

app = FastAPI(
    title="Fairdata Download Service API",
    description="Provides secure access to Fairdata published datasets via on-the-fly zip packaging and download of published datasets or dataset folders, or individual dataset file download.",
    version="2",
    default_response_class=PrettyJSONResponse,
    openapi_tags=tags_metadata,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json"
)

service_started = new_timestamp()

logger.info("Download Service v3 API Started")


# === Utilities ===


def hex_to_base64_digest(hex_str: str) -> str:
    # Convert hex string to bytes, then to base64 string
    bytes_obj = bytes.fromhex(hex_str)
    return base64.b64encode(bytes_obj).decode('utf-8')


def serve_manifest_file(filename: str):
    cache_dir = get_required_env_var('DOWNLOAD_CACHE_DIR')
    file_path = os.path.join(cache_dir, "manifests", filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"ResourceSync file {filename} not found")
    return FileResponse(
        path=file_path,
        media_type="application/xml",
        content_disposition_type="inline"
    )


def one_year_from_today():
    future_date = datetime.now(timezone.utc) + timedelta(days=365)
    return future_date.strftime('%Y-%m-%dT00:00:00Z')


def extract_preview_link_headers(soup: BeautifulSoup):

    link_headers = []

    for link_tag in soup.find_all("link"):

        rel = link_tag.get("rel")
        href = link_tag.get("href")
        media_type = link_tag.get("type")

        if not rel or not href or href == "ro-crate-metadata.json":
            continue

        # Format multiple 'rel' values cleanly if present as a list
        rel_str = " ".join(rel) if isinstance(rel, list) else rel

        # Format RFC 8288 / RFC 5988 HTTP Link header
        link_entry = f'<{href}>; rel="{rel_str}"'
        if media_type:
            link_entry += f'; type="{media_type}"'

        link_headers.append(link_entry)

    return link_headers


# === Robot / .well-known / ResourceSync endpoints ===


@app.get("/robots.txt", include_in_schema=False)
async def get_robots_txt():
    download_host = get_required_env_var('DOWNLOAD_HOST')
    content = f"""User-agent: *
Allow: /guide
Allow: /api/docs
Allow: /api/preview/
Allow: /api/metadata/
Disallow: /webdav/

Sitemap: https://{download_host}/sitemap.xml
Sitemap: https://{download_host}/.well-known/resourcesync
"""
    return Response(content=content, media_type="text/plain")


@app.get("/sitemap.xml", include_in_schema=False)
async def get_sitemap_xml():
    return serve_manifest_file("sitemap.xml")


@app.get("/.well-known/security.txt", include_in_schema=False)
async def get_security():
    content = f"""# Fairdata Download Service Security Policy
Contact: mailto:security@csc.fi
Expires: {one_year_from_today()}
Policy: https://csc.fi/en/security-privacy-data-policy-and-open-source-policy/
Preferred-Languages: en, fi, sv"""
    return Response(content=content, media_type="text/plain")


@app.get("/.well-known/resourcesync", include_in_schema=False)
async def get_resourcesync_source_description():
    download_host = get_required_env_var('DOWNLOAD_HOST')
    content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:rs="http://www.openarchives.org/rs/terms/">
  <rs:md capability="description"/>
  <url>
    <loc>https://{download_host}/.well-known/resourcesync/resourcelist.xml</loc>
    <rs:md capability="resourcelist"/>
  </url>
  <url>
    <loc>https://{download_host}/.well-known/resourcesync/changelist.xml</loc>
    <rs:md capability="changelist"/>
  </url>
</urlset>"""
    return Response(content=content, media_type="application/xml")


@app.get("/.well-known/resourcesync/resourcelist.xml", include_in_schema=False)
async def get_resourcesync_resourcelist():
    return serve_manifest_file("resourcelist.xml")


@app.get("/.well-known/resourcesync/changelist.xml", include_in_schema=False)
async def get_resourcesync_changelist():
    return serve_manifest_file("changelist.xml")


# === Public endpoints ===


@app.get(
    "/api/status",
    tags=["Public"],
    response_class=PrettyJSONResponse,
    responses={
        200: {"description": "OK"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"} # Also if IDA is offline, since then files are not available
    },
    summary="Reports the current status of the service"
)
async def api_status() -> PrettyJSONResponse:
    if os.path.exists(f"{get_required_env_var('IDA_DATA_ROOT')}/control/OFFLINE"):
        raise HTTPException(status_code=503, detail="Service Unavailable")
    return PrettyJSONResponse({ "service_started": service_started })


@app.get(
    "/api/available/{dataset_id}",
    tags=["Public"],
    response_class=PlainTextResponse,
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Check dataset share availability",
)
async def api_available(dataset_id: DatasetId = Path(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
     )):
    checksum_pathname = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json.sha256"
    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")
    return PlainTextResponse("Dataset share exists and is available for access", status_code=200)


@app.get(
    "/api/preview/{dataset_id}",
    tags=["Public"],
    responses={
        200: {"description": "OK"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Retrieve the preview for a specific dataset",
)
async def api_get_preview(
    request: Request,

    dataset_id: DatasetId = Path(
        description="Dataset id",
        example=DATASET_ID_EXAMPLE
    )
):
    dataset_share_root = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}"
    checksum_pathname = f"{dataset_share_root}/ro-crate-metadata.json.sha256"
    preview_pathname = f"{dataset_share_root}/ro-crate-preview.html"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    # Before serving the dataset preview, replace the content of the dataset package documentation section, which
    # is only relevant for the locally accessed dataset package and not for previews viewed online, with a link to
    # the dataset Data view in Etsin, providing a means to access the dataset content via Etsin.

    try:
        with open(preview_pathname, "r", encoding="utf-8") as f:
            html_content = f.read()
        soup = BeautifulSoup(html_content, "html.parser")
        target_div = soup.find("div", {"id": "dataset_package_documentation"})
        if target_div:
            target_div.clear()
            simulate_production = os.environ.get('SIMULATE_PRODUCTION')
            if simulate_production:
                domain = "fairdata.fi"
            else:
                download_host = get_required_env_var('DOWNLOAD_HOST')
                fqdn_no_port = download_host.split(':', 1)[0]
                parts = fqdn_no_port.split('.')
                domain = '.'.join(parts[1:]) if len(parts) > 1 else fqdn_no_port
            dataset_url = f"https://etsin.{domain}/dataset/{dataset_id}/data"
            new_p = soup.new_tag("p")
            new_a = soup.new_tag("a", href=dataset_url, target="_blank")
            new_a.string = "Fairdata Etsin service."
            new_p.append("This Fairdata dataset is accessible via the ")
            new_p.append(new_a)
            target_div.append(new_p)

        # Remove local ro-crate-metadata.json signposts from HTML DOM when serving over HTTP
        for link_tag in soup.find_all("link", href="ro-crate-metadata.json"):
            link_tag.decompose()

        headers = {
            "Content-Type": "text/html; charset=utf-8",
        }

        # Join extracted links as a comma-separated list per RFC 8288
        link_headers = extract_preview_link_headers(soup)
        if link_headers:
            headers["Link"] = ", ".join(link_headers)

        return Response(
            content=str(soup),
            headers=headers
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Preview HTML file not found")
    except Exception as e:
        logger.error(f"Unexpected error serving preview for {dataset_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@app.head(
    "/api/preview/{dataset_id}",
    tags=["Public"],
    responses={
        200: {"description": "OK with FAIR Signposting Link headers"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
    },
    summary="Retrieve HTTP headers and FAIR Signposting metadata for a specific dataset preview",
)
async def api_head_preview(
    request: Request,
    dataset_id: DatasetId = Path(
        description="Dataset id",
        example=DATASET_ID_EXAMPLE
    )
):
    dataset_share_root = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}"
    checksum_pathname = f"{dataset_share_root}/ro-crate-metadata.json.sha256"
    preview_pathname = f"{dataset_share_root}/ro-crate-preview.html"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    try:
        with open(preview_pathname, "r", encoding="utf-8") as f:
            html_content = f.read()

        soup = BeautifulSoup(html_content, "html.parser")

        headers = {
            "Content-Type": "text/html; charset=utf-8",
        }

        # Join extracted links as a comma-separated list per RFC 8288
        link_headers = extract_preview_link_headers(soup)
        if link_headers:
            headers["Link"] = ", ".join(link_headers)

        # HEAD responses MUST NOT return a body
        return Response(
            status_code=200,
            headers=headers
        )

    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Preview HTML file not found")
    except Exception as e:
        logger.error(f"Unexpected error extracting headers for {dataset_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")


@app.get(
    "/api/metadata/{dataset_id}",
    tags=["Public"],
    responses={
        200: {"description": "OK"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Retrieve the metadata for a specific dataset",
)
async def api_get_metadata(
    request: Request,
    dataset_id: DatasetId = Path(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
    ),
    package: Literal["true", "false"] = Query(
        "false",
        description="Specify whether the RO-Crate metadata should describe the abstract detached dataset (default) or the package dataset"
    )
):
    dataset_share_root = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}"
    checksum_pathname = f"{dataset_share_root}/ro-crate-metadata.json.sha256"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    if package == "true":
        metadata_pathname = f"{dataset_share_root}/ro-crate-metadata.json"
    else:
        metadata_pathname = f"{dataset_share_root}-ro-crate-metadata.json"

    if not os.path.exists(metadata_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    try:
        with open(checksum_pathname, "r", encoding="utf-8") as f:
            checksum = f.read().strip()
        etag = f'"{checksum}"'
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304)
        # 1. Use content type application/json for maximum compatibility
        # 2. Add a Link header to inform FDO agents it's JSON-LD
        return FileResponse(
            path=metadata_pathname,
            media_type="application/json",
            headers={
                "Digest": f"sha-256={hex_to_base64_digest(checksum)}",
                "ETag": etag,
                "Link": '<http://www.w3.org/ns/json-ld#Context>; rel="http://www.w3.org/ns/json-ld#context"',
            }
        )
    except json.JSONDecodeError:
        logger.error(f"Corrupted metadata file for dataset {dataset_id}")
        raise HTTPException(status_code=500, detail="Metadata file is not valid JSON")
    except Exception as e:
        logger.error(f"Unexpected error serving metadata for {dataset_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.head(
    "/api/metadata/{dataset_id}",
    tags=["Public"],
    responses={
        200: {"description": "OK"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Retrieve info about the metadata for a specific dataset, including FAIR Signposting relations",
)
async def api_get_metadata_status(
    dataset_id: DatasetId = Path(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
     )
):
    metadata_pathname = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json"
    checksum_pathname = f"{metadata_pathname}.sha256"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    try:
        with open(checksum_pathname, "r", encoding="utf-8") as f:
            checksum = f.read().strip()
        file_stats = os.stat(metadata_pathname)
        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(file_stats.st_size),
            "Last-Modified": format_date_time(file_stats.st_mtime),
            "Digest": f"sha-256={hex_to_base64_digest(checksum)}",
            "ETag": f'"{checksum}"',
            "Link": '<http://www.w3.org/ns/json-ld#Context>; rel="http://www.w3.org/ns/json-ld#context"'
        }
        return Response(status_code=200, headers=headers)
    except Exception as e:
        logger.error(f"Unexpected error inspecting metadata for {dataset_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get(
    "/api/download",
    tags=["Public"],
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"},
    },
    summary="Download a zip package file containing the entire dataset package, a specific dataset subfolder, or an individual dataset file"
)
async def api_download(
    access_id: SimpleToken = Query(
        description="Temporary dataset share access id",
        example=SIMPLE_TOKEN_EXAMPLE
    ),
    access_token: Base62Token = Query(
        description="Temporary dataset share access token",
        example=BASE62_TOKEN_EXAMPLE
    ),
    scope: RelativePathname | None = Query(
        default=None,
        description="Scope corresponding to a relative pathname of a folder or file",
        example=PATHNAME_EXAMPLE
    )
):

    logger.debug(f"DOWNLOAD PARAMETERS access_id={access_id}, access_token={access_token}, scope={scope}")

    try:
        expiration = validate_temporary_dataset_share_access_token(access_id, access_token)
    except:
        expiration = None

    if not expiration:
        raise HTTPException(status_code=401, detail="Unauthorized")

    auth_dataset_file = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/temporary-share-access-auth/{access_id}.dataset"
    dataset_id = None
    try:
        with open(auth_dataset_file, "r", encoding="utf-8") as fh:
            dataset_id = fh.read().strip()
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail=f"Dataset id file not found: {auth_dataset_file}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read dataset id file {auth_dataset_file}: {e}")

    if not dataset_id:
        raise HTTPException(status_code=500, detail="Dataset id not found in dataset id file {auth_dataset_file}")

    share_package_root = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/temporary-share-access-webdav/{access_id}/{dataset_id}"

    if scope and scope.startswith('/'):
        scope = scope.lstrip('/')

    logger.debug(f"DOWNLOAD PARAMETERS 2 access_id={access_id}, access_token={access_token}, scope={scope}")

    if scope:
        target = os.path.join(share_package_root, 'dataset', scope)
    else:
        target = share_package_root

    logger.info(f"DOWNLOAD TARGET: {target}")

    if not os.path.exists(target):
        raise HTTPException(status_code=404, detail=f"Download target not found: {target}")

    if os.path.isfile(target):

        filename = os.path.basename(target)
        filesize = os.path.getsize(target)
        event_base = f"{dataset_id} / FILE / {normalize_metrics_event_pathname(scope)}"

        async def _file_sender():
            try:
                async with await anyio.open_file(target, mode="rb") as f:
                    async for chunk in f:
                        yield chunk
                publish_metrics_event(f"{event_base} / SUCCESS")
            except Exception:
                publish_metrics_event(f"{event_base} / FAILURE")
                raise

        return StreamingResponse(
            _file_sender(),
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(filesize)
            }
        )

    if os.path.isdir(target):

        zs = ZipStream()
        open_files = []

        # If target is share_package_root, use dataset_id as top-level folder name in
        # generated zip file; otherwise, use target basename as top-level folder name,
        # and add contents of target folder recursively to zip

        complete_download = False

        if target == share_package_root:
            complete_download = True
            zip_root = target
            topname = dataset_id
        else:
            zip_root = target
            topname = os.path.basename(target)

        for root, _, files in os.walk(zip_root):
            for fname in files:
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, zip_root)
                arcname = os.path.join(topname, rel)
                fh = open(full, "rb")
                open_files.append(fh)
                zs.add(fh, arcname=arcname)

        filename = f"{topname}.zip"

        if complete_download:
            event_base = f"{dataset_id} / COMPLETE"
        else:
            event_base = f"{dataset_id} / PARTIAL / {normalize_metrics_event_pathname(scope)}"

        def _close_all():
            for fh in open_files:
                try:
                    fh.close()
                except Exception:
                    pass

        async def _zip_sender():
            try:
                for chunk in zs:
                    yield chunk
                publish_metrics_event(f"{event_base} / SUCCESS")
            except Exception:
                publish_metrics_event(f"{event_base} / FAILURE")
                raise
            finally:
                _close_all()

        return StreamingResponse(
            _zip_sender(),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )


# === Internal endpoints ===


@app.get(
    "/api/test",
    tags=["Internal"],
    response_class=HTMLResponse,
    responses={
        200: {"description": "OK"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Provides web form for testing the behavior of the authorize endpoint, with results shown in user-friendly web page for evaluating service behavior",
)
async def api_test_form(request: Request) -> HTMLResponse:

    if os.environ.get("ENVIRONMENT") == "PRODUCTION":
        raise HTTPException(status_code=403, detail="Forbidden")

    dataset_id = os.environ.get('TEST_DATASET_ID', '')
    scope = ""
    access_id = ""
    access_token = ""
    lifespan = ""

    access_id_cookie_name = f"{dataset_id}_access_id"
    access_token_cookie_name = f"{dataset_id}_access_token"

    access_id = request.cookies.get(access_id_cookie_name)
    access_token = request.cookies.get(access_token_cookie_name)

    if not (access_id and access_token):
        access_id = ""
        access_token = ""

    html_content = f"""
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8" />
    <title>Download Service Test Form</title>
    <style>
        body {{
            font-family: sans-serif;
            text-align: center;  /* horizontal centering */
            margin: 2em;
            background-color: #f9f9f9;
        }}
        form {{
            display: inline-block;  /* center the form as a block */
            text-align: left;
        }}
        table {{
            border-collapse: collapse;
            margin: auto;
        }}
        td {{
            padding: 6px 10px;
        }}
        input[type="text"] {{
             width: 100ch;
        }}
        .buttons {{
            text-align: center;
            margin-top: 2em;
        }}
    </style>
</head>
<body>
    <form action="/api/test" method="post">
        <table>
            <tr>
                <td><label for="dataset_id">dataset_id</label></td>
                <td><code><input type="text" id="dataset_id" name="dataset_id" value="{dataset_id}"/></code></td>
            </tr>
            <tr>
                <td><label for="scope">scope</label></td>
                <td><code><input type="text" id="scope" name="scope" value="{scope}"/></code></td>
            </tr>
            <tr>
                <td><label for="access_id">access_id</label></td>
                <td><code><input type="text" id="access_id" name="access_id" value="{access_id}"/></code></td>
            </tr>
            <tr>
                <td><label for="access_token">access_token</label></td>
                <td><code><input type="text" id="access_token" name="access_token" value="{access_token}"/></code></td>
            </tr>
            <tr>
                <td><label for="lifespan">lifespan</label></td>
                <td><code><input type="text" id="lifespan" name="lifespan" value="{lifespan}"/></code></td>
            </tr>
            <tr>
                <td><label for="options">Show</label></td>
                <td>
                    All details
                    <input type="checkbox" id="show_all" name="show_all" value="true"/>
                    &nbsp;&nbsp;&nbsp;
                    <select id="language" name="language">
                        <option value="" selected disabled>language</option>
                        <option value="en">English</option>
                        <option value="fi">Suomi</option>
                        <option value="sv">Svenska</option>
                    </select>
                    &nbsp;&nbsp;&nbsp;
                    <select id="platform" name="platform">
                        <option value="" selected disabled>platform</option>
                        <option value="windows">Windows</option>
                        <option value="macos">MacOS</option>
                        <option value="linux">Linux</option>
                        <option value="other">Other</option>
                    </select>
                </td>
            </tr>
            <tr>
                <td><label for="new_share">New share</label></td>
                <td><input type="checkbox" id="new_share" name="new_share" value="true"/></td>
            </tr>
        </table>
        <p class="buttons">
            <button type="submit">Submit</button>
            &nbsp;&nbsp;&nbsp;
            <button type="button" onclick="
                document.getElementById('dataset_id').value='';
                document.getElementById('scope').value='';
                document.getElementById('access_id').value='';
                document.getElementById('access_token').value='';
                document.getElementById('lifespan').value='';
                document.getElementById('new_share').checked=false;
                document.getElementById('show_all').checked=false;
                document.getElementById('language').value='';
                document.getElementById('platform').value='';
            ">Clear</button>
            &nbsp;&nbsp;&nbsp;
            <button type="button" onclick="window.location.href = window.location.pathname + '?_=' + Date.now();">Reset</button>
        </p>
    </form>
</body>
</html>
"""
    return HTMLResponse(content=html_content, status_code=200)


@app.post(
    "/api/test",
    tags=["Internal"],
    response_class=RedirectResponse,
    responses={
        303: {"description": "See other"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Returns the results of test authentication in user-friendly web page for evaluating service behavior",
)
async def api_test(request: Request) -> RedirectResponse:

    if os.environ.get("ENVIRONMENT") == "PRODUCTION":
        raise HTTPException(status_code=403, detail="Forbidden")

    form_data = await request.form()

    dataset_id = form_data.get("dataset_id", '')
    scope = form_data.get("scope", '')
    access_id = form_data.get("access_id", '')
    access_token = form_data.get("access_token", '')
    lifespan = form_data.get("lifespan", '')
    new_share = form_data.get("new_share", '')
    show_all = form_data.get("show_all", '')
    language = form_data.get("language", '')
    platform = form_data.get("platform", '')

    logger.debug(f"TEST FORM DATA: dataset_id={dataset_id}, scope={scope}, access_id={access_id}, access_token={access_token}, lifespan={lifespan}, new_share={new_share}, show_all={show_all}, language={language}, platform={platform}")

    if lifespan:
        lifespan = int(lifespan)

    access_id_cookie_name = f"{dataset_id}_access_id"
    access_token_cookie_name = f"{dataset_id}_access_token"

    if not (access_id and access_token):
        access_id_cookie_value = request.cookies.get(access_id_cookie_name)
        access_token_cookie_value = request.cookies.get(access_token_cookie_name)
        if access_id_cookie_value and access_token_cookie_value:
            access_id = access_id_cookie_value
            access_token = access_token_cookie_value

    if new_share:
        access_id = None
        access_token = None

    try:
        authorization = authorize_temporary_dataset_share_access(dataset_id, scope, access_id, access_token, lifespan)
    except Exception as e:
        raise HTTPException(status_code=404)

    dataset_id = authorization.get("dataset_id")
    scope = authorization.get("scope")
    access_id = authorization.get("access_id")
    access_token = authorization.get("access_token")
    url_encoded_scope = urllib.parse.quote(scope, safe="")

    guidance_url = "".join([
        f"/api/guidance?dataset_id={dataset_id}",
        f"&scope={url_encoded_scope}",
        f"&access_id={access_id}",
        f"&access_token={access_token}",
        f"&show_all={show_all}",
        f"&language={language}",
        f"&platform={platform}"
    ])

    response = RedirectResponse(url=guidance_url, status_code=303)
    response.set_cookie(key=access_id_cookie_name, value=access_id, path="/", httponly=True, max_age=lifespan)
    response.set_cookie(key=access_token_cookie_name, value=access_token, path="/", httponly=True, max_age=lifespan)
    return response


@app.get(
    "/api/guidance",
    tags=["Internal"],
    response_class=HTMLResponse,
    responses={
        200: {"description": "OK"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Returns temporary dataset share access guidance as user-friendly web page",
)
async def api_guidance(
    request: Request,
    dataset_id: DatasetId = Query(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
    ),
    scope: Pathname = Query(
         description="Scope corresponding to a relative pathname of a folder or file",
         example=PATHNAME_EXAMPLE
    ),
    access_id: SimpleToken = Query(
         description="Temporary dataset share access id",
         example=SIMPLE_TOKEN_EXAMPLE
    ),
    access_token: Base62Token = Query(
         description="Temporary dataset share access token",
         example=BASE62_TOKEN_EXAMPLE
    ),
    show_all: BooleanString | None = Query(
         default=None,
         description="Show all details",
         example="true"
    ),
    language: Language | None = Query(
         default=None,
         description="Show specified language options",
         example="fi"
    ),
    platform: Platform | None = Query(
         default=None,
         description="Show specified platform options",
         example="windows"
    )
) -> HTMLResponse:

    try:

        if os.environ.get("ENVIRONMENT") == "PRODUCTION":
            raise HTTPException(status_code=403, detail="Forbidden")

        details = generate_temporary_dataset_share_access_details(dataset_id, scope, access_id, access_token)

        if not language:
            accept_language = request.headers.get("accept-language")
            detected_lang = None
            if accept_language:
                detected_lang = accept_language.split(",")[0].split("-")[0].strip().lower()
            if detected_lang in ("en", "fi", "sv"):
                language = detected_lang
            else:
                language = "en"

        if platform == "other":
            platform = None
        elif not platform:
            ua = request.headers.get("user-agent", "").lower()
            if "mac" in ua:
                platform = "macos"
            elif "win" in ua:
                platform = "windows"
            elif "linux" in ua:
                platform = "linux"

        html_content = f"""
    <!doctype html>
    <html lang="en">
    <head>
        <meta charset="utf-8" />
        <title>Temporary Dataset Share Details</title>
        <style>
            body {{
                font-family: Arial, Helvetica, sans-serif;
                font-weight: 100;
                font-style: normal;
                font-size: 1em;
                text-align: center;
                margin: 2em;
                background-color: #ffffff;
            }}
            table {{
                border-collapse: collapse;
                border: 1px solid black;
                margin: auto;
            }}
            th, td {{
                border: 1px solid black;
                text-align: left;
                padding: 10px;
            }}
            a {{
                color: #0076a3;
                text-decoration: none;
            }}
            a:hover {{
                text-decoration: underline;
            }}
            tt {{
                color: #595959;
                font-size: 1em;
            }}
        </style>
    </head>
    <body>"""

        if language == 'fi':
            html_content = f"""{html_content}
        <p>
            <a href="https://{get_required_env_var('DOWNLOAD_HOST')}/guide/Dataset_Download_Guide_fi.html" target="_blank">Fairdata Aineiston Latausopas</a>
        </p>"""
        elif language == 'sv':
            html_content = f"""{html_content}
        <p>
            <a href="https://{get_required_env_var('DOWNLOAD_HOST')}/guide/Dataset_Download_Guide_sv.html" target="_blank">Fairdata Dataset Nedladdningsguide</a>
        </p>"""
        else:
            html_content = f"""{html_content}
        <p>
            <a href="https://{get_required_env_var('DOWNLOAD_HOST')}/guide/Dataset_Download_Guide_en.html" target="_blank">Fairdata Dataset Download Guide</a>
        </p>"""

        html_content = f"""{html_content}
        <table>"""

        if show_all:
            html_content = f"""{html_content}
            <tr><th>dataset_id</th><td><code>{details.get('dataset_id')}</code></td></tr>
            <tr><th>scope</td><td><code>{details.get('scope')}</code></td></tr>
            <tr><th>access_id</th><td><code>{details.get('access_id')}</code></td></tr>
            <tr><th>access_token</th><td><code>{details.get('access_token')}</code></td></tr>
            <tr><th>expires</th><td><code>{details.get('expires')}</code></td></tr>
            <tr><th>sitemap.xml</th><td><code><a href="{details.get('sitemap_url')}" target="_blank">{details.get('sitemap_url')}</a></code></td></tr>
            <tr><th>resourcelist.xml</th><td><code><a href="{details.get('resourcelist_url')}" target="_blank">{details.get('resourcelist_url')}</a></code></td></tr>
            <tr><th>changelist.xml</th><td><code><a href="{details.get('changelist_url')}" target="_blank">{details.get('changelist_url')}</a></code></td></tr>
            <tr><th>preview_url</th><td><code><a href="{details.get('preview_url')}" target="_blank">{details.get('preview_url')}</a></code></td></tr>
            <tr><th>metadata_url</th><td><code><a href="{details.get('metadata_url')}" target="_blank">{details.get('metadata_url')}</a></code></td></tr>"""

        html_content = f"""{html_content}
            <tr><th>download_url</th><td><code><a href="{details.get('download_url')}">{details.get('download_url')}</a></code></td></tr>
            <tr><th>curl</th><td><code>{details.get('curl')}</code></td></tr>
            <tr><th>wget</th><td><code>{details.get('wget')}</code></td></tr>
            <tr><th>rclone_copy</th><td><code>{details.get('rclone_copy')}</code></td></tr>"""

        if show_all:
            html_content = f"""{html_content}
            <tr><th>rclone_ls</th><td><code>{details.get('rclone_ls')}</code></td></tr>
            <tr><th>rclone_mount</th><td><code>{details.get('rclone_mount')}</code></td></tr>"""

        if show_all or (language == 'en' and platform == 'windows'):
            html_content = f"""{html_content}
            <tr><th>windows_mount_en</th><td>{details.get('windows_mount_en')}</td></tr>"""

        if show_all or (language == 'en' and platform == 'macos'):
            html_content = f"""{html_content}
            <tr><th>macos_mount_en</th><td>{details.get('macos_mount_en')}</td></tr>"""

        if show_all or (language == 'en' and platform == 'linux'):
            html_content = f"""{html_content}
            <tr><th>linux_mount_en</th><td>{details.get('linux_mount_en')}</td></tr>"""

        if show_all or (language == 'fi' and platform == 'windows'):
            html_content = f"""{html_content}
            <tr><th>windows_mount_fi</th><td>{details.get('windows_mount_fi')}</td></tr>"""

        if show_all or (language == 'fi' and platform == 'macos'):
            html_content = f"""{html_content}
            <tr><th>macos_mount_fi</th><td>{details.get('macos_mount_fi')}</td></tr>"""

        if show_all or (language == 'fi' and platform == 'linux'):
            html_content = f"""{html_content}
            <tr><th>linux_mount_fi</th><td>{details.get('linux_mount_fi')}</td></tr>"""

        if show_all or (language == 'sv' and platform == 'windows'):
            html_content = f"""{html_content}
            <tr><th>windows_mount_sv</th><td>{details.get('windows_mount_sv')}</td></tr>"""

        if show_all or (language == 'sv' and platform == 'macos'):
            html_content = f"""{html_content}
            <tr><th>macos_mount_sv</th><td>{details.get('macos_mount_sv')}</td></tr>"""

        if show_all or (language == 'sv' and platform == 'linux'):
            html_content = f"""{html_content}
            <tr><th>linux_mount_sv</th><td>{details.get('linux_mount_sv')}</td></tr>"""

        if show_all or (language == 'en' and platform not in ('windows', 'macos', 'linux')):
            html_content = f"""{html_content}
            <tr><th>rclone_mount_en</th><td><code>{details.get('rclone_mount_en')}</code></td></tr>"""

        if show_all or (language == 'fi' and platform not in ('windows', 'macos', 'linux')):
            html_content = f"""{html_content}
            <tr><th>rclone_mount_fi</th><td><code>{details.get('rclone_mount_fi')}</code></td></tr>"""

        if show_all or (language == 'sv' and platform not in ('windows', 'macos', 'linux')):
            html_content = f"""{html_content}
            <tr><th>rclone_mount_sv</th><td><code>{details.get('rclone_mount_sv')}</code></td></tr>"""

        if show_all or language == 'en':
            html_content = f"""{html_content}
            <tr><th>rclone_copy_en</th><td><code>{details.get('rclone_copy_en')}</code></td></tr>"""

        if show_all or language == 'fi':
            html_content = f"""{html_content}
            <tr><th>rclone_copy_fi</th><td><code>{details.get('rclone_copy_fi')}</code></td></tr>"""

        if show_all or language == 'sv':
            html_content = f"""{html_content}
            <tr><th>rclone_copy_sv</th><td><code>{details.get('rclone_copy_sv')}</code></td></tr>"""

        html_content = f"""{html_content}
        </table>
    </body>
    </html>
    """
        return HTMLResponse(content=html_content, status_code=200)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

# === Restricted endpoints (bearer token required) ===


@app.post(
    "/api/authorize",
    tags=["Restricted"],
    response_model=Authorization,
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Authorize access to a specific dataset share",
    dependencies=[Depends(require_bearer_token)],
)
async def api_authorize(payload: Authorize_POST):
    """
    Authorizes access to a specific dataset share and returns authorization and access details
    """

    dataset_id = payload.dataset_id
    metadata_pathname = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json"
    checksum_pathname = f"{metadata_pathname}.sha256"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    scope = payload.scope
    access_id = payload.access_id
    access_token = payload.access_token

    authorization = authorize_temporary_dataset_share_access(dataset_id, scope, access_id, access_token)

    return PrettyJSONResponse(authorization)


@app.post(
    "/api/generate/{dataset_id}",
    tags=["Restricted"],
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Generate a dataset share for a specific dataset, if not already generated",
    dependencies=[Depends(require_bearer_token)],
)
async def api_generate_dataset_share(
    dataset_id: DatasetId = Path(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
     )
):
    """
    Generates a dataset share for a specific dataset, if not already generated
    """

    metadata_pathname = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json"
    checksum_pathname = f"{metadata_pathname}.sha256"

    if os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share already exists")

    generate_dataset_share(dataset_id)

    return Response(status_code=200)


@app.post(
    "/api/flush/{dataset_id}",
    tags=["Restricted"],
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Flush an existing dataset share, revoking all existing temporary dataset share access",
    dependencies=[Depends(require_bearer_token)],
)
async def api_flush_dataset_share(
    dataset_id: DatasetId = Path(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
     )
):
    """
    Flushes an existing dataset share, revoking all existing temporary dataset share access
    """

    metadata_pathname = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json"
    checksum_pathname = f"{metadata_pathname}.sha256"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    flush_dataset_share(dataset_id)

    return Response(status_code=200)


@app.post(
    "/api/update/{dataset_id}",
    tags=["Restricted"],
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Update an existing dataset share, revoking all existing temporary dataset share access and regenerating the dataset share",
    dependencies=[Depends(require_bearer_token)],
)
async def api_update_dataset_share(
    dataset_id: DatasetId = Path(
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
     )
):
    """
    Updates an existing dataset share, revoking all existing temporary dataset share access and regenerating the dataset share
    """

    metadata_pathname = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/ro-crate-metadata.json"
    checksum_pathname = f"{metadata_pathname}.sha256"

    if not os.path.exists(checksum_pathname):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")

    generate_dataset_share(dataset_id, force=True)

    return Response(status_code=200)


@app.post(
    "/api/revoke/{access_id}",
    tags=["Restricted"],
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Revoke a specific temporary dataset share access, making it immediately inaccessible",
    dependencies=[Depends(require_bearer_token)],
)
async def api_revoke_temporary_dataset_share(
    access_id: SimpleToken = Path(
         description="Temporary dataset share access id",
         example=SIMPLE_TOKEN_EXAMPLE
     )
):
    """
    Revokes a specific temporary dataset share access
    """

    revoke_temporary_dataset_share_access(access_id)

    return Response(status_code=200)


@app.post(
    "/api/validate",
    tags=["Restricted"],
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Validate access_token against access_id in token payload and ensure token is not expired",
    dependencies=[Depends(require_bearer_token)],
)
async def api_validate_access_token(payload: Validate_POST):
    """
    Validates access token against access id in token payload and ensures token is not expired
    """
    try:
        validate_temporary_dataset_share_access_token(payload.access_id, payload.access_token)
        return Response(status_code=200)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token validation failed: {e}")
