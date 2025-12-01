#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 2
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
import re
import json
import logging
from typing import Optional, Any
from fastapi import FastAPI, Request, HTTPException, status, Depends, Header, Path, Query
from fastapi.responses import RedirectResponse, PlainTextResponse, JSONResponse, HTMLResponse, FileResponse, StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.background import BackgroundTask
from zipstream import ZipStream
from json_canonical import canonicalize
from download.models import *
from download.core import *

if sys.version_info < (3, 12):
    raise ImportError("This implementation requires Python 3.12 or later.")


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
    def render(self, content: Any) -> bytes:
        if content is None:
            return b"null"
        return canonicalize(content).encode("utf-8")


class PrettyCanonicalJSONResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
        if content is None:
            return b"null\n"
        return (json.dumps(canonicalize(content), indent=4) + "\n").encode("utf-8")


class PrettyJSONResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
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

logger.info("Download Service v2 API Started")


# === Public endpoints ===


@app.get(
    "/api/status",
    tags=["Public"],
    response_class=PrettyJSONResponse,
    responses={
        200: {"description": "OK"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Reports the current status of the service; 503 implies IDA is offline"
)
async def api_status() -> PrettyJSONResponse:
    if os.path.exists(f"{get_required_env_var('IDA_DATA_ROOT')}/control/OFFLINE"):
        raise HTTPException(status_code=503, detail="Service Unavailable")
    return PrettyJSONResponse({ "service_started": service_started })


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
    summary="Returns a zip file of a dataset share or dataset folder, or attachment with dataset file"
)
async def api_download(
    share_id: SimpleToken = Query(
         ...,
         description="Temporary dataset share id",
         example=SIMPLE_TOKEN_EXAMPLE
    ),
    share_token: Base62Token = Query(
         ...,
         description="Temporary dataset share token",
         example=BASE62_TOKEN_EXAMPLE
    ),
    scope: Optional[Pathname] = Query(
         "",
         description="Scope pathname of dataset folder or file",
         example=PATHNAME_EXAMPLE
    ),
    dataset_only: Optional[bool] = Query(
        False, description="Return only dataset content without packaging",
        example="true"
    ),
):

    try:
        expiration = validate_temporary_dataset_share_token(share_id, share_token)
    except:
        expiration = None

    if not expiration:
        raise HTTPException(status_code=401, detail="Unauthorized")

    htaccess = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/temporary-shares/{share_id}/.htaccess"
    dataset_id = None
    try:
        with open(htaccess, "r", encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r'\s*AuthName\s+"([^"]+)"', line)
                if m:
                    dataset_id = m.group(1)
                    break
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail=f".htaccess not found: {htaccess}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read .htaccess: {e}")

    if not dataset_id:
        raise HTTPException(status_code=500, detail="Dataset id not found in .htaccess AuthName")

    share_package_root = f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/temporary-shares/{share_id}/{dataset_id}"
    dataset_content_root = os.path.join(share_package_root, "content", "data")

    if scope:
        target = os.path.join(dataset_content_root, scope.lstrip('/'))
    elif dataset_only:
        target = dataset_content_root
    else:
        target = share_package_root

    logger.info(f"DOWNLOAD TARGET: {target}")

    if not os.path.exists(target):
        raise HTTPException(status_code=404, detail=f"Download target not found: {target}")

    if os.path.isfile(target):
        filename = os.path.basename(target)
        return FileResponse(
            path=target,
            filename=filename,
            media_type="application/octet-stream",
        )

    if os.path.isdir(target):
        zs = ZipStream()
        open_files = []

        # If target is share_package_root or dataset_content_root, use dataset_id as top-level folder name
        # in geneated zip file; otherwise, use target basename as top-level folder name; and add contents
        # of target folder recursively to zip

        if target == share_package_root or target == dataset_content_root:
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

        if scope:
            filename = f"{topname}.zip"
        else:
            filename = f"{dataset_id}.zip"

        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

        def _close_all():
            for fh in open_files:
                try:
                    fh.close()
                except Exception:
                    pass

        return StreamingResponse(
            iter(zs),
            media_type="application/zip",
            headers=headers,
            background=BackgroundTask(_close_all),
        )


@app.get(
    "/api/test",
    tags=["Internal"],
    response_class=HTMLResponse,
    responses={
        200: {"description": "OK"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Provides web form for testing behavior of authorize endpoint, with results shown in user-friendly web page for evaluating service behavior",
)
async def api_test_form(request: Request) -> HTMLResponse:

    if os.environ.get("ENVIRONMENT") == "PRODUCTION":
        raise HTTPException(status_code=403, detail="Forbidden")

    dataset_id = os.path.basename(os.environ.get('TEST_DATASET', ''))
    scope = ""
    share_id = ""
    share_token = ""
    lifespan = ""

    share_id_cookie_name = f"{dataset_id}_share_id"
    share_token_cookie_name = f"{dataset_id}_share_token"

    share_id = request.cookies.get(share_id_cookie_name)
    share_token = request.cookies.get(share_token_cookie_name)

    if not (share_id and share_token):
        share_id = ""
        share_token = ""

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
                <td><tt><input type="text" id="dataset_id" name="dataset_id" value="{dataset_id}"/></tt></td>
            </tr>
            <tr>
                <td><label for="scope">scope</label></td>
                <td><tt><input type="text" id="scope" name="scope" value="{scope}"/></tt></td>
            </tr>
            <tr>
                <td><label for="share_id">share_id</label></td>
                <td><tt><input type="text" id="share_id" name="share_id" value="{share_id}"/></tt></td>
            </tr>
            <tr>
                <td><label for="share_token">share_token</label></td>
                <td><tt><input type="text" id="share_token" name="share_token" value="{share_token}"/></tt></td>
            </tr>
            <tr>
                <td><label for="lifespan">lifespan</label></td>
                <td><tt><input type="text" id="lifespan" name="lifespan" value="{lifespan}"/></tt></td>
            </tr>
            <tr>
                <td><label for="new_share">New share</label></td>
                <td><input type="checkbox" id="new_share" name="new_share" value="true"/></td>
            </tr>
            <tr>
                <td><label for="dataset_only">Dataset content only</label></td>
                <td><input type="checkbox" id="dataset_only" name="dataset_only" value="true"/></td>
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
        </table>
        <p class="buttons">
            <button type="submit">Submit</button>
            &nbsp;&nbsp;&nbsp;
            <button type="button" onclick="
                document.getElementById('dataset_id').value='';
                document.getElementById('scope').value='';
                document.getElementById('share_id').value='';
                document.getElementById('share_token').value='';
                document.getElementById('lifespan').value='';
                document.getElementById('new_share').checked=false;
                document.getElementById('dataset_only').checked=false;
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
    summary="Returns results of test authentication in user-friendly web page for evaluating service behavior",
)
async def api_test(request: Request) -> RedirectResponse:

    if os.environ.get("ENVIRONMENT") == "PRODUCTION":
        raise HTTPException(status_code=403, detail="Forbidden")

    form_data = await request.form()

    dataset_id = form_data.get("dataset_id", '')
    scope = form_data.get("scope", '')
    share_id = form_data.get("share_id", '')
    share_token = form_data.get("share_token", '')
    lifespan = form_data.get("lifespan", '')
    new_share = form_data.get("new_share", '')
    dataset_only = form_data.get("dataset_only", '')
    show_all = form_data.get("show_all", '')
    language = form_data.get("language", '')
    platform = form_data.get("platform", '')

    logger.debug(f"TEST FORM DATA: dataset_id={dataset_id}, scope={scope}, share_id={share_id}, share_token={share_token}, lifespan={lifespan}, new_share={new_share}, dataset_only={dataset_only}, show_all={show_all}, language={language}, platform={platform}")

    if lifespan:
        lifespan = int(lifespan)

    share_id_cookie_name = f"{dataset_id}_share_id"
    share_token_cookie_name = f"{dataset_id}_share_token"

    if not (share_id and share_token):
        share_id_cookie_value = request.cookies.get(share_id_cookie_name)
        share_token_cookie_value = request.cookies.get(share_token_cookie_name)
        if share_id_cookie_value and share_token_cookie_value:
            share_id = share_id_cookie_value
            share_token = share_token_cookie_value

    if new_share:
        share_id = None
        share_token = None

    authorization = authorize_temporary_dataset_share(dataset_id, scope, share_id, share_token, lifespan, dataset_only=(dataset_only == 'true'))

    dataset_id = authorization.get("dataset_id")
    scope = authorization.get("scope")
    share_id = authorization.get("share_id")
    share_token = authorization.get("share_token")
    url_encoded_scope = urllib.parse.quote(scope, safe="")

    guidance_url = "".join([
        f"/api/guidance?dataset_id={dataset_id}",
        f"&scope={url_encoded_scope}",
        f"&share_id={share_id}",
        f"&share_token={share_token}",
        f"&dataset_only={dataset_only}",
        f"&show_all={show_all}",
        f"&language={language}",
        f"&platform={platform}"
    ])

    response = RedirectResponse(url=guidance_url, status_code=303)
    response.set_cookie(key=share_id_cookie_name, value=share_id, path="/", httponly=True, max_age=lifespan)
    response.set_cookie(key=share_token_cookie_name, value=share_token, path="/", httponly=True, max_age=lifespan)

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
         ...,
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
    ),
    scope: Pathname = Query(
         ...,
         description="Scope corresponding to a folder or file relative pathname",
         example=PATHNAME_EXAMPLE
    ),
    share_id: SimpleToken = Query(
         ...,
         description="Temporary dataset share id",
         example=SIMPLE_TOKEN_EXAMPLE
    ),
    share_token: Base62Token = Query(
         ...,
         description="Temporary dataset share token",
         example=BASE62_TOKEN_EXAMPLE
    ),
    dataset_only: Optional[BooleanString] = Query(
         "",
         description="Return only dataset content without packaging",
         example="true"
    ),
    show_all: Optional[BooleanString] = Query(
         "",
         description="Show all details",
         example="true"
    ),
    language: Optional[Language] = Query(
         "",
         description="Show specified language options",
         example="fi"
    ),
    platform: Optional[Platform] = Query(
         "",
         description="Show specified platform options",
         example="windows"
    )
) -> HTMLResponse:

    if os.environ.get("ENVIRONMENT") == "PRODUCTION":
        raise HTTPException(status_code=403, detail="Forbidden")

    details = generate_temporary_dataset_share_details(dataset_id, scope, share_id, share_token, dataset_only)

    if not language:
        accept_language = request.headers.get("accept-language")
        detected_lang = None
        if accept_language:
            detected_lang = accept_language.split(",")[0].split("-")[0].strip().lower()
        if detected_lang in ("en", "fi", "sv"):
            language = detected_lang
        else:
            language = "en"

    if not platform:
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
        <a href="https://{get_required_env_var('DOWNLOAD_HOST')}/guide/Dataset_Download_Guide_fi.html">Fairdata Aineiston Latausopas</a>
    </p>"""
    elif language == 'sv':
        html_content = f"""{html_content}
    <p>
        <a href="https://{get_required_env_var('DOWNLOAD_HOST')}/guide/Dataset_Download_Guide_sv.html">Fairdata Dataset Nedladdningsguide</a>
    </p>"""
    else:
        html_content = f"""{html_content}
    <p>
        <a href="https://{get_required_env_var('DOWNLOAD_HOST')}/guide/Dataset_Download_Guide_en.html">Fairdata Dataset Download Guide</a>
    </p>"""

    html_content = f"""{html_content}
    <table>"""

    if show_all:
        html_content = f"""{html_content}
        <tr><th>dataset_id</th><td><tt>{details.get('dataset_id')}</tt></td></tr>
        <tr><th>scope</td><td><tt>{details.get('scope')}</tt></td></tr>
        <tr><th>share_id</th><td><tt>{details.get('share_id')}</tt></td></tr>
        <tr><th>share_token</th><td><tt>{details.get('share_token')}</tt></td></tr>
        <tr><th>expires</th><td><tt>{details.get('expires')}</tt></td></tr>"""

    html_content = f"""{html_content}
        <tr><th>download_url</th><td><tt><a href="{details.get('download_url')}">{details.get('download_url')}</a></tt></td></tr>
        <tr><th>curl</th><td><tt>{details.get('curl')}</tt></td></tr>
        <tr><th>wget</th><td><tt>{details.get('wget')}</tt></td></tr>
        <tr><th>rclone_copy</th><td><tt>{details.get('rclone_copy')}</tt></td></tr>"""

    if show_all:
        html_content = f"""{html_content}
        <tr><th>rclone_ls</th><td><tt>{details.get('rclone_ls')}</tt></td></tr>
        <tr><th>rclone_mount</th><td><tt>{details.get('rclone_mount')}</tt></td></tr>"""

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

    html_content = f"""{html_content}
    </table>
</body>
</html>
"""
    return HTMLResponse(content=html_content, status_code=200)


# === Restricted endpoints (bearer token required) ===


@app.post(
    "/api/authorize",
    tags=["Restricted"],
    response_model=Authorization,
    responses={
        200: {"description": "OK"},
        400: {"description": "Bad Request"},
        401: {"description": "Unauthorized"},
        422: {"description": "Unprocessable Entity"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Authorize access to dataset",
    dependencies=[Depends(require_bearer_token)],
)
async def api_authorize(payload: Authorize_POST):
    """
    Authorizes access to a dataset share and returns authorization details
    """
    dataset_id = payload.dataset_id
    scope = payload.scope
    share_id = payload.share_id
    share_token = payload.share_token
    dataset_only = payload.dataset_only
    return PrettyJSONResponse(authorize_temporary_dataset_share(dataset_id, scope, share_id, share_token, dataset_only=dataset_only))


@app.get(
    "/api/available/{dataset_id}",
    tags=["Restricted"],
    response_class=PlainTextResponse,
    responses={
        200: {"description": "OK"},
        401: {"description": "Unauthorized"},
        404: {"description": "Not Found"},
        500: {"description": "Server Error"},
        503: {"description": "Service Unavailable"}
    },
    summary="Check dataset availability",
    dependencies=[Depends(require_bearer_token)],
)
async def api_available(dataset_id: DatasetId = Path(
         ...,
         description="Dataset id",
         example=DATASET_ID_EXAMPLE
     )):
    if not os.path.exists(f"{get_required_env_var('DOWNLOAD_CACHE_DIR')}/dataset-shares/{dataset_id}/README.html"):
        raise HTTPException(status_code=404, detail="Dataset share not found or not ready")
    return PlainTextResponse("Dataset share exists and is available for access", status_code=200)
