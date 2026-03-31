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

import os
import sys
import string
import random
import hmac
import hashlib
import time
import urllib
import urllib.parse
import json
import subprocess
import pwd
import grp
import stat
import shutil
import urllib3
import pathlib
import logging
from typing import Any, Dict, List, Optional
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from datetime import date, datetime, timezone
from json_canonical import canonicalize
from rocrate_validator import services, models
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


if sys.version_info < (3, 12):
    raise ImportError("This implementation requires Python 3.12 or later.")


logger = logging.getLogger("api")


PROJECT_USER_PREFIX = 'PSO_'
STAGING_FOLDER_SUFFIX = '+'
BASE62_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
SIGNATURE_LENGTH = 16

# This list of safe characters, for use by urlib.parse.quote() and related functions, permits structural URI characters
# and common filesystem punctuation that do not require escaping for interpretation of JSON-LD "@id" values as URIs, while
# forcing the encoding of spaces, double quotes, question marks, percent signs, etc. which must always be escaped:
SAFE_RO_CRATE_ID_CHARS = "/:#[]@!$&'()*+,;="

LICENSE_DESCRIPTIONS = {
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0",
        "@type": "CreativeWork",
        "name": "Creative Commons CC0 1.0 Universal (CC0 1.0) Public Domain Dedication",
        "url": "https://spdx.org/licenses/CC0-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC0-1.0",
            "https://creativecommons.org/publicdomain/zero/1.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "url": "https://spdx.org/licenses/CC-BY-4.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-4.0",
            "https://creativecommons.org/licenses/by/4.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-4.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-4.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)",
        "url": "https://spdx.org/licenses/CC-BY-SA-4.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-SA-4.0",
            "https://creativecommons.org/licenses/by-sa/4.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-4.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-4.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-4.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-4.0",
            "https://creativecommons.org/licenses/by-nc/4.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ODC-PDDL-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ODC-PDDL-1.0",
        "@type": "CreativeWork",
        "name": "Open Data Commons Public Domain Dedication and License 1.0",
        "url": "https://spdx.org/licenses/PDDL-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ODC-PDDL-1.0",
            "https://opendatacommons.org/licenses/pddl/1-0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ODbL-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ODbL-1.0",
        "@type": "CreativeWork",
        "name": "Open Data Commons Open Database License 1.0",
        "url": "https://spdx.org/licenses/ODbL-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ODbL-1.0",
            "https://opendatacommons.org/licenses/odbl/1-0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ODC-BY-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ODC-BY-1.0",
        "@type": "CreativeWork",
        "name": "Open Data Commons Attribution License 1.0",
        "url": "https://spdx.org/licenses/ODC-BY-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ODC-BY-1.0",
            "https://opendatacommons.org/licenses/by/1-0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/GFDL-1.3-no-cover-texts-no-invariant-sections": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/GFDL-1.3-no-cover-texts-no-invariant-sections",
        "@type": "CreativeWork",
        "name": "GNU Free Documentation License 1.3 with no cover texts and no invariant sections",
        "url": "https://spdx.org/licenses/GFDL-1.3-no-cover-texts-no-invariant-sections.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/GFDL-1.3-no-cover-texts-no-invariant-sections",
            "https://www.gnu.org/licenses/fdl-1.3.html"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-3.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-3.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution 3.0 Unported (CC BY 3.0)",
        "url": "https://spdx.org/licenses/CC-BY-3.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-3.0",
            "https://creativecommons.org/licenses/by/3.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-3.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-3.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-ShareAlike 3.0 Unported (CC BY-SA 3.0)",
        "url": "https://spdx.org/licenses/CC-BY-SA-3.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-SA-3.0",
            "https://creativecommons.org/licenses/by-sa/3.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-3.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-3.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial 3.0 Unported (CC BY-NC 3.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-3.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-3.0",
            "https://creativecommons.org/licenses/by-nc/3.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-2.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-2.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution 2.0 Generic (CC BY 2.0)",
        "url": "https://spdx.org/licenses/CC-BY-2.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-2.0",
            "https://creativecommons.org/licenses/by/2.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-2.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-2.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-ShareAlike 2.0 Generic (CC BY-SA 2.0)",
        "url": "https://spdx.org/licenses/CC-BY-SA-2.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-SA-2.0",
            "https://creativecommons.org/licenses/by-sa/2.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-2.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-2.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial 2.0 Generic (CC BY-NC 2.0",
        "url": "https://spdx.org/licenses/CC-BY-NC-2.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-2.0",
            "https://creativecommons.org/licenses/by-nc/2.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-1.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution 1.0 Generic (CC BY 1.0)",
        "url": "https://spdx.org/licenses/CC-BY-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-1.0",
            "https://creativecommons.org/licenses/by/1.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-1.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-ShareAlike 1.0 Generic (CC BY-SA 1.0)",
        "url": "https://spdx.org/licenses/CC-BY-SA-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-SA-1.0",
            "https://creativecommons.org/licenses/by-sa/1.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-1.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial 1.0 Generic (CC BY-NC 1.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-1.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-1.0",
            "https://creativecommons.org/licenses/by-nc/1.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/other": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/other",
        "@type": "CreativeWork",
        "name": "Other",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/other"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/other-open": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/other-open",
        "@type": "CreativeWork",
        "name": "Other (Open)",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/other-open"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/other-pd": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/other-pd",
        "@type": "CreativeWork",
        "name": "Other (Public Domain)",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/other-pd"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/other-at": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/other-at",
        "@type": "CreativeWork",
        "name": "Other (Attribution)",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/other-at"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/other-nc": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/other-nc",
        "@type": "CreativeWork",
        "name": "Other (Non-Commercial)",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/other-nc"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/other-closed": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/other-closed",
        "@type": "CreativeWork",
        "name": "Other (Not Open)",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/other-closed"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/notspecified": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/notspecified",
        "@type": "CreativeWork",
        "name": "License Not Specified",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/notspecified"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/Apache-2.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/Apache-2.0",
        "@type": "CreativeWork",
        "name": "Apache Software License 2.0",
        "url": "https://spdx.org/licenses/Apache-2.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/Apache-2.0",
            "https://www.apache.org/licenses/LICENSE-2.0"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinPUB-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinPUB-1.0",
        "@type": "CreativeWork",
        "name": "CLARIN PUB (Public) End-User License 1.0",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ClarinPUB-1.0",
            "https://www.clarin.eu/content/clarin-pub-license-v10"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinACA-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinACA-1.0",
        "@type": "CreativeWork",
        "name": "CLARIN ACA (Academic) End-User License 1.0",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ClarinACA-1.0",
            "https://www.clarin.eu/content/clarin-aca-license-v10"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinACA%2BNC-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinACA%2BNC-1.0",
        "@type": "CreativeWork",
        "name": "CLARIN ACA+NC (Academic, Non-Commercial) End-User License 1.0",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ClarinACA%2BNC-1.0",
            "https://www.clarin.eu/content/clarin-aca-license-v10"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinRES-1.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinRES-1.0",
        "@type": "CreativeWork",
        "name": "CLARIN RES (Restricted) End-User License 1.0",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/ClarinRES-1.0",
            "https://www.clarin.eu/content/clarin-res-license-v10"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-ND-3.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-ND-3.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NoDerivs 3.0 Unported (CC BY-ND 3.0)",
        "url": "https://spdx.org/licenses/CC-BY-ND-3.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-ND-3.0",
            "https://creativecommons.org/licenses/by-nd/3.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-ND-4.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-ND-4.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NoDerivatives 4.0 International (CC BY-ND 4.0)",
        "url": "https://spdx.org/licenses/CC-BY-ND-4.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-ND-4.0",
            "https://creativecommons.org/licenses/by-nd/4.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-SA-3.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-SA-3.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported (CC BY-NC-SA 3.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-SA-3.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-SA-3.0",
            "https://creativecommons.org/licenses/by-nc-sa/3.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-SA-4.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-SA-4.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-SA-4.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-SA-4.0",
            "https://creativecommons.org/licenses/by-nc-sa/4.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-ND-3.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-ND-3.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial-NoDerivs 3.0 Unported (CC BY-NC-ND 3.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-ND-3.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-ND-3.0",
            "https://creativecommons.org/licenses/by-nc-nd/3.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-ND-4.0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-ND-4.0",
        "@type": "CreativeWork",
        "name": "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International (CC BY-NC-ND 4.0)",
        "url": "https://spdx.org/licenses/CC-BY-NC-ND-4.0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/CC-BY-NC-ND-4.0",
            "https://creativecommons.org/licenses/by-nc-nd/4.0/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/undernegotiation": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/undernegotiation",
        "@type": "CreativeWork",
        "name": "Under negotiation",
        "seeAlso": "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/undernegotiation"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/MIT": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/MIT",
        "@type": "CreativeWork",
        "name": "MIT License",
        "url": "https://spdx.org/licenses/MIT.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/MIT",
            "https://opensource.org/license/mit/"
        ]
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/MIT-0": {
        "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/MIT-0",
        "@type": "CreativeWork",
        "name": "MIT No Attribution License (MIT-0)",
        "url": "https://spdx.org/licenses/MIT-0.jsonld",
        "seeAlso": [
            "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/license/codes/MIT-0",
            "https://opensource.org/license/mit-0/"
        ]
    },
    "https://www.gnu.org/licenses/agpl-3.0.html": {
        "@id": "https://www.gnu.org/licenses/agpl-3.0.html",
        "@type": "CreativeWork",
        "name": "GNU Affero General Public License v3.0 (AGPL-3.0)",
        "url": "https://spdx.org/licenses/AGPL-3.0-only.jsonld",
        "seeAlso": "https://www.gnu.org/licenses/agpl-3.0.html"
    }
}


def new_timestamp() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def get_required_env_var(var_name: str):
    value = os.environ.get(var_name)
    if not value:
        raise Exception(f"Error: {var_name} is undefined")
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


def get_iso_datetime(datetime_string: str) -> str:
    """Returns ISO 8601 UTC Zulu datetime based on specified datatime string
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


def generate_local_graph_id() -> str:
    """Return a dynamically generated token for use as a local graph identifier"""
    chars = string.ascii_lowercase + string.digits
    token = ''.join(random.choices(chars, k=6))
    return f"#{token}"


def generate_ro_crate_id(pathname):
    return urllib.parse.quote(pathname, SAFE_RO_CRATE_ID_CHARS)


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
        raise Exception("Invalid payload format") from e

    return payload


def generate_temporary_dataset_share_id() -> str:
    """
    Generate a new temporary dataset share id which is not in use for any other share.
    """

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")

    if not download_cache_root:
        raise Exception("DOWNLOAD_CACHE_DIR is not defined in the configuration")

    temporary_shares_root = os.path.join(download_cache_root, "temporary-shares")

    chars = string.ascii_lowercase + string.digits

    while True:
        share_id = ''.join(random.choices(chars, k=6))
        share_path = os.path.join(temporary_shares_root, share_id)
        if not os.path.isdir(share_path):
            return share_id


def generate_temporary_dataset_share_token(share_id: str, lifespan: int = None) -> str:
    """
    Generate a compact alphanumeric token containing temporary dataset share_id and expiration.
    """

    if lifespan:
        max_lifespan = int(get_required_env_var("DATASET_SHARE_TOKEN_MAX_LIFESPAN"))
        if lifespan > max_lifespan:
            lifespan = max_lifespan
    else:
        lifespan = int(get_required_env_var("DATASET_SHARE_TOKEN_LIFESPAN"))

    expiration = int(time.time()) + lifespan * 24 * 3600
    payload = {"id": share_id, "exp": expiration}
    secret = get_required_env_var("DATASET_SHARE_TOKEN_SECRET")

    return encode_signed_token(secret, payload)


def validate_temporary_dataset_share_token(share_id: str, share_token: str):
    """
    Validate the temporary dataset share token and return token expiration if valid.
    Throws exception if invalid or expired.
    """

    if not share_id:
        raise Exception("Invalid share_id")

    if not share_token:
        raise Exception("Invalid share_token")

    token_secret = get_required_env_var("DATASET_SHARE_TOKEN_SECRET")

    payload = decode_signed_token(token_secret, share_token)

    # Validate expiration
    if payload.get("exp") is None or payload["exp"] < time.time():
        raise Exception("Expired token")

    # Validate share ID
    if payload.get("id") != share_id:
        raise Exception("Invalid share id")

    return payload["exp"]


def generate_temporary_dataset_share(dataset_id: str, lifespan: int = None):

    download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")

    temporary_shares_root = os.path.join(download_cache_root, "temporary-shares")
    temporary_shares_auth_root = os.path.join(download_cache_root, "temporary-shares-auth")

    if not os.path.exists(temporary_shares_root):
        os.makedirs(temporary_shares_root, exist_ok=True)
        fix_permissions(temporary_shares_root)

    if not os.path.exists(temporary_shares_auth_root):
        os.makedirs(temporary_shares_auth_root, exist_ok=True)
        fix_permissions(temporary_shares_auth_root)

    try:
        share_id = generate_temporary_dataset_share_id()
    except:
        pass

    if not share_id:
        raise Exception("Failed to generate new temporary dataset share id")

    if not lifespan:
        lifespan_env = get_required_env_var("DATASET_SHARE_TOKEN_LIFESPAN")
        lifespan = int(lifespan_env)

    try:
        share_token = generate_temporary_dataset_share_token(share_id, lifespan)
    except:
        pass

    if not share_token:
        raise Exception("Failed to generate new temporary dataset share token")

    try:
        expiration = validate_temporary_dataset_share_token(share_id, share_token)
    except Exception:
        raise Exception("Failed to extract expiration timestamp from new temporary dataset share token")

    dataset_share_dir = os.path.join(download_cache_root, "dataset-shares", dataset_id)
    sentinel_file_path = os.path.join(dataset_share_dir, "ro-crate-metadata.json.sha256")

    if not os.path.isdir(dataset_share_dir):
        raise Exception(f"No dataset share exists for the specified dataset {dataset_id}")

    if not os.path.isfile(sentinel_file_path):
        raise Exception(f"The dataset share for the specified dataset {dataset_id} is not ready for use")

    auth_dir = os.path.join(download_cache_root, "temporary-shares-auth")
    share_root_dir = os.path.join(download_cache_root, "temporary-shares", share_id)
    os.makedirs(auth_dir, exist_ok=True)
    os.makedirs(os.path.join(share_root_dir, dataset_id), exist_ok=True)

    htpasswd_path = os.path.join(auth_dir, f"{share_id}.htpasswd")
    subprocess.run(
        ["htpasswd", "-b", "-c", htpasswd_path, share_id, share_token],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    fix_permissions(htpasswd_path)

    htaccess_path = os.path.join(share_root_dir, ".htaccess")
    with open(htaccess_path, "w") as f:
        f.write(
            f'AuthType Basic\n'
            f'AuthName "{dataset_id}"\n'
            f'AuthUserFile {htpasswd_path}\n'
            f'Require valid-user\n'
        )
    fix_permissions(htaccess_path)

    htexp_path = os.path.join(auth_dir, f"{share_id}.htexp")
    with open(htexp_path, "w") as f:
        f.write(str(expiration))
    fix_permissions(htexp_path)

    fix_permissions(share_root_dir)

    mount_target = os.path.join(share_root_dir, dataset_id)
    subprocess.run([
        "sudo", "bindfs",
        "-o", "ro,force-user=download,force-group=apache",
        "--perms=u=rX,g=rX,o=",
        "--resolve-symlinks",
        dataset_share_dir,
        mount_target
    ], check=True)

    return {
        "dataset_id": dataset_id,
        "share_id": share_id,
        "share_token": share_token,
        "expiration": expiration,
        "temporary_share_root": share_root_dir
    }


def generate_temporary_dataset_share_details(dataset_id: str, scope: str, share_id: str, share_token: str):

    if scope:
        scope = scope.lstrip('/')

    logger.debug(f"GENERATE DETAILS PARAMETERS dataset_id={dataset_id}, scope={scope}, share_id={share_id}, share_token={share_token}")

    expiration = validate_temporary_dataset_share_token(share_id, share_token)
    expires_utc = datetime.fromtimestamp(expiration, timezone.utc)
    expires_iso = expires_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Construct URLs and commands

    download_host = get_required_env_var("DOWNLOAD_HOST")
    download_url = f"https://{download_host}/api/download?share_id={share_id}&share_token={share_token}"

    if scope:
        encoded_scope = urllib.parse.quote(scope, safe="")
        download_url += f"&scope={encoded_scope}"
        share_path = f"{dataset_id}/{scope}"
        target = scope.split("/")[-1]
    else:
        share_path = dataset_id
        target = dataset_id

    curl_cmd = f"curl -f -O -J --progress-bar '{download_url}'"
    wget_cmd = f"wget --content-disposition --show-progress '{download_url}'"
    rclone_ls = (
        f"rclone ls ':webdav:{share_path}' --webdav-url 'https://{download_host}/webdav/{share_id}' "
        f"--webdav-user {share_id} --webdav-pass $(rclone obscure {share_token}) --config /dev/null"
    )
    rclone_copy = (
        f"rclone copy ':webdav:{share_path}' './{target}' "
        f"--header 'Accept-Encoding: identity' " # Fixes .Rdata size mismatch with 9.7 kernel FUSE updates
        f"--webdav-url 'https://{download_host}/webdav/{share_id}' "
        f"--webdav-user {share_id} --webdav-pass $(rclone obscure {share_token}) "
        f"--config /dev/null --progress --no-traverse --log-level NOTICE "
    )
    rclone_mount = (
        f"mkdir ./{target}; "
        f"rclone mount ':webdav:{share_path}' ./{target} "
        f"--header 'Accept-Encoding: identity' " # Fixes .Rdata size mismatch with 9.7 kernel FUSE updates
        f"--webdav-url 'https://{download_host}/webdav/{share_id}' --webdav-user {share_id} "
        f"--webdav-pass $(rclone obscure {share_token}) --config /dev/null "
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
        To mount the dataset share locally in Windows:
    </p>
    <p>
        <ol>
            <li>Open File Explorer</li>
            <li>Right click on ”Network” in the left sidebar and select ”Map Network Drive”</li>
            <li>In the ”Folder” field, enter <tt>\\\\{download_host}@SSL\\webdav\\{share_id}</tt>, select the option ”Connect using different credentials”, and click ”Finish”</li>
            <li>When prompted for credentials, enter the following:<br>
                <b {label_bold}>Username:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Password:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        The successfully mounted dataset package will appear under <tt>This&nbsp;PC</tt> with the chosen drive letter and
        the dataset package will be available in the subfolder <tt>{dataset_id}</tt>.
    </p>
</div>
"""
    windows_mount_fi = f"""
<div {snippet}>
    <p>
        Dataset-jaon liittäminen paikallisesti Windowsissa:
    </p>
    <p>
        <ol>
            <li>Avaa Resurssienhallinta</li>
            <li>Napsauta hiiren kakkospainikkeella vasemman sivupalkin kohtaa ”Verkko” ja valitse ”Yhdistä verkkolevyyn”</li>
            <li>Kirjoita ”Kansio”-kenttään <tt>\\\\{download_host}@SSL\\webdav\\{share_id}</tt>, valitse vaihtoehto ”Muodosta yhteys eri tunnistetiedoilla” ja napsauta ”Valmis”</li>
            <li>Kun järjestelmä kysyy tunnistetietoja, syötä seuraavat tiedot:<br>
                <b {label_bold}>Käyttäjänimi:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Salasana:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        Liitetty dataset-paketti näkyy <tt>Tämä&nbsp;PC</tt> -kohdassa valitulla asemakirjaimella ja dataset on
        saatavilla alikansiossa <tt>{dataset_id}</tt>.
    </p>
</div>
"""
    windows_mount_sv = f"""
<div {snippet}>
    <p>
        För att montera en datasetdelning lokalt i Windows:
    </p>
    <p>
        <ol>
            <li>Öppna Utforskaren</li>
            <li>Högerklicka på ”Nätverk” i det vänstra sidofältet och välj ”Anslut nätverksenhet”</li>
            <li>I fältet ”Mapp”, ange <tt>\\\\{download_host}@SSL\\webdav\\{share_id}</tt>, markera alternativet ”Anslut med andra autentiseringsuppgifter” och klicka på ”Slutför”</li>
            <li>När du blir ombedd att ange autentiseringsuppgifter, fyll i följande:<br>
                <b {label_bold}>Användarnamn:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Lösenord:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        Den monterade datasetpaketet visas under <tt>Den&nbsp;här&nbsp;datorn</tt> med den valda enhetsbeteckningen
        och datasetpaketet finns tillgängligt i undermappen <tt>{dataset_id}</tt>.
    </p>
</div>
"""

    macos_mount_en = f"""
<div {snippet}>
    <p>
        To mount the dataset share locally in MacOS:
    </p>
    <p>
        <ol>
            <li>Open the Finder and type Command-K or from the "Go" menu select "Connect to Server"</li>
            <li>In the server URL input field, enter <tt>https://{download_host}/webdav/{share_id}</tt> and click "Connect"</li>
            <li>When prompted for credentials, enter the following:<br>
                <b {label_bold}>Name:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Password:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        The successfully mounted dataset package will be accessible as <tt>/Volumes/{share_id}/{dataset_id}</tt>
    </p>
</div>
"""
    macos_mount_fi = f"""
<div {snippet}>
    <p>
        Dataset-jaon liittäminen paikallisesti MacOS:ssa:
    </p>
    <p>
        <ol>
            <li>Avaa Finder ja paina Command-K tai valitse "Go" → "Connect to Server"</li>
            <li>Kirjoita palvelimen URL-kenttään <tt>https://{download_host}/webdav/{share_id}</tt> ja napsauta "Connect"</li>
            <li>Kirjautumista pyydettäessä anna seuraavat tiedot:<br>
                <b {label_bold}>Nimi:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Salasana:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        Liitetty dataset-paketti on käytettävissä polussa <tt>/Volumes/{share_id}/{dataset_id}</tt>
    </p>
</div>
"""
    macos_mount_sv = f"""
<div {snippet}>
    <p>
        För att montera en datasetdelning lokalt i MacOS:
    </p>
    <p>
        <ol>
            <li>Öppna Finder och tryck Kommando-K eller välj ”Anslut till server” från menyn ”Gå”</li>
            <li>I fältet för server-URL, ange <tt>https://{download_host}/webdav/{share_id}</tt> och klicka på ”Anslut”</li>
            <li>När du blir ombedd om inloggningsuppgifter, ange följande:<br>
                <b {label_bold}>Namn:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Lösenord:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        Det monterade datasetpaketet kommer att vara tillgängligt som <tt>/Volumes/{share_id}/{dataset_id}</tt>
    </p>
</div>
"""

    linux_mount_en = f"""
<div {snippet}>
    <p>
        To mount the dataset share locally in Linux Ubuntu (GNOME/Nautilus):
    </p>
    <p>
        <ol>
            <li>Open the <b>Files</b> application (Nautilus)</li>
            <li>From the left sidebar, click <b>Other Locations</b></li>
            <li>At the bottom, in the "Connect to Server" field, enter
            <tt>davs://{download_host}/webdav/{share_id}</tt>
            and click <b>Connect</b></li>
            <li>When prompted, choose <b>Registered User</b> and enter:<br>
                <b {label_bold}>Username:</b> <tt>{share_id}</tt><br>
                <b {label_bold}>Password:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        The mounted dataset package will appear in the left sidebar under "Other Locations" as <tt>{share_id}</tt> and can be
        accessed under <tt>/run/user/&lt;uid&gt;/gvfs/dav:host={download_host},ssl=true,prefix=%2Fwebdav/{share_id}/{dataset_id}</tt>.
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
        Dataset-jaon liittäminen paikallisesti Linux Ubuntussa (GNOME/Nautilus):
    </p>
    <p>
        <ol>
            <li>Avaa <b>Files</b>-sovellus (Nautilus)</li>
            <li>Vasemman sivupalkin kautta valitse <b>Other Locations</b></li>
            <li>Alareunassa "Connect to Server" -kenttään kirjoita
                <tt>davs://{download_host}/webdav/{share_id}</tt>
                ja napsauta <b>Connect</b></li>
            <li>Kirjautumista pyydettäessä valitse <b>Registered User</b> ja anna:<br>
                <b {label_bold_long}>Käyttäjätunnus:</b> <tt>{share_id}</tt><br>
                <b {label_bold_long}>Salasana:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        Liitetty dataset-paketti näkyy vasemmassa sivupalkissa "Other Locations" -kohdassa nimellä <tt>{share_id}</tt>
        ja siihen pääsee käsiksi polusta
        <tt>/run/user/&lt;uid&gt;/gvfs/dav:host={download_host},ssl=true,prefix=%2Fwebdav/{share_id}/{dataset_id}</tt>.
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
        För att montera en datasetdelning lokalt i Linux Ubuntu (GNOME/Nautilus):
    </p>
    <p>
        <ol>
            <li>Öppna programmet <b>Filer</b> (Nautilus)</li>
            <li>Klicka på <b>Andra platser</b> i sidofältet till vänster</li>
            <li>Längst ned, i fältet ”Anslut till server”, ange
                <tt>davs://{download_host}/webdav/{share_id}</tt>
                och klicka på <b>Anslut</b></li>
            <li>När du blir ombedd, välj <b>Registrerad användare</b> och ange:<br>
                <b {label_bold_long}>Användarnamn:</b> <tt>{share_id}</tt><br>
                <b {label_bold_long}>Lösenord:</b> <tt>{share_token}</tt></li>
        </ol>
    </p>
    <p>
        Det monterade datasetpaketet visas i sidofältet under ”Andra platser” som <tt>{share_id}</tt> och kan nås
        under
        <tt>/run/user/&lt;uid&gt;/gvfs/dav:host={download_host},ssl=true,prefix=%2Fwebdav/{share_id}/{dataset_id}</tt>.
    </p>
    <p>
        Andra Linux-varianter bör fungera på liknande sätt. Se användardokumentationen för din specifika
        Linux-variant eller skrivbordsmiljö för instruktioner om hur man monterar fjärrdelningar via WebDAV.
    </p>
</div>
"""

    return {
        "dataset_id": dataset_id,
        "scope": scope,
        "share_id": share_id,
        "share_token": share_token,
        "expires": expires_iso,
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
        "linux_mount_sv": linux_mount_sv
    }


def authorize_temporary_dataset_share(
        dataset_id: str,
        scope: str = None,
        share_id: str = None,
        share_token: str = None,
        lifespan: int = None
    ):

    if scope:
        scope = scope.lstrip('/')

    logger.debug(f"AUTHORIZE PARAMETERS dataset_id={dataset_id}, scope={scope}, share_id={share_id}, share_token={share_token}, lifespan={lifespan}")

    if not lifespan:
        lifespan_env = get_required_env_var("DATASET_SHARE_TOKEN_LIFESPAN")
        lifespan = int(lifespan_env)

    expiration = None

    if share_id and share_token:
        try:
            expiration = validate_temporary_dataset_share_token(share_id, share_token)
        except:
            expiration = None

    # if no share_id + share_token were provided, or the provided share_id + share_token are invalid (no expiration obtained)
    # then generate a new temporary dataset share

    if not expiration:
        share_details = generate_temporary_dataset_share(dataset_id, lifespan)
        share_id = share_details['share_id']
        share_token= share_details['share_token']
        expiration = validate_temporary_dataset_share_token(share_id, share_token)

    if not (share_id and share_token and expiration):
        raise Exception (f"Failed to create new temporary dataset share for dataset {dataset_id}")

    return (generate_temporary_dataset_share_details(dataset_id, scope, share_id, share_token))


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
        if simulate_links or os.path.exists(source_pathname):
            os.makedirs(os.path.dirname(target_pathname), exist_ok=True)
            if simulate_links:
                sys.stdout.write(f"Simulating mirrored file: /{relative_pathname}\n")
                pathlib.Path(target_pathname).touch()
            else:
                sys.stdout.write(f"Mirroring file: /{relative_pathname}\n")
                if os.path.lexists(target_pathname):
                    os.remove(target_pathname)
                os.symlink(source_pathname, target_pathname)
        else:
            raise Exception(f"Source file {source_pathname} does not exist")


def convert_metax_to_rocrate(dataset, dataset_files):
    """
    Create an RO-Crate metadata description from Metax dataset and file metadata.

    Args:
        dataset (dict):       Metax v3 dataset metadata.
        dataset_files (dict): Metax v3 file metadata.

    Returns:
        dict, dict: Tuple of RO-Crate object and dataset object as Python dictionaries.
    """

    ro_crate_dataset = {
        "@id": "./",
        "@type": "Dataset",
        "hasPart": [{ "@id": "#dataset_package_resources" }]
    }

    ro_crate_graph = [
        {
            "@id": "ro-crate-metadata.json",
            "@type": "CreativeWork",
            "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"},
            "about": {"@id": "./"},
            "license": { "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0" },
            "description": "RO-Crate Metadata File Descriptor (this file)"
        },
        {
            "@id": "ro-crate-metadata.json.sha256",
            "@type": "CreativeWork",
            "name": "Checksum of ro-crate-metadata.json file",
            "encodingFormat": "text/plain",
            "description": "SHA256 checksum for verifying the integrity of the ro-crate-metadata.json file."
        },
        ro_crate_dataset
    ]

    # URL
    download_host = get_required_env_var("DOWNLOAD_HOST")
    fqdn_no_port = download_host.split(':', 1)[0]
    parts = fqdn_no_port.split('.')
    domain = '.'.join(parts[1:]) if parts and len(parts) > 1 else fqdn_no_port
    ro_crate_dataset["url"] = f"https://etsin.{domain}/dataset/{dataset["id"]}"

    # Name
    ro_crate_dataset["name"] = get_lang_string(dataset.get("title"))

    # Description
    ro_crate_dataset["description"] = get_lang_string(dataset.get("description"))

    # Licenses
    licenses = []
    added_to_graph = {}
    for license in dataset.get("access_rights", {}).get("license", []):
        id = generate_ro_crate_id(get_first_key_value(license, [ "custom_url", "url", "id" ]))
        # License (mapped to SPDX URL where possible, else as defined in Metax metadata)
        licenses.append({ "@id": id })
        if not added_to_graph.get(id): 
            license_description = LICENSE_DESCRIPTIONS.get(id)
            if not license_description:
                license_description = {
                    "@id": id,
                    "@type": "CreativeWork",
                    "description": get_lang_string(license.get("description")),
                    "name": get_lang_string(license.get("pref_label"))
                }
            if license_description:
                ro_crate_graph.append(license_description)
                added_to_graph[id] = True
    if len(licenses) == 0:
        id = "http://uri.suomi.fi/codelist/fairdata/license/code/notspecified"
        licenses.append({ "@id": id })
        if not added_to_graph.get(id): 
            license_description = LICENSE_DESCRIPTIONS.get(id)
            if license_description:
                ro_crate_graph.append(license_description)
    ro_crate_dataset["license"] = licenses[0] if licenses and len(licenses) == 1 else (licenses or None)

    # Add license descriptions for licenses used for dataset package resources explicitly, separately from dataset content
    for id in [ "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0",
                "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0",
                "https://www.gnu.org/licenses/agpl-3.0.html" ]:
        if not added_to_graph.get(id): 
            license_description = LICENSE_DESCRIPTIONS.get(id)
            if license_description:
                ro_crate_graph.append(license_description)
                added_to_graph[id] = True
    
    # Published
    ro_crate_dataset["datePublished"] = dataset.get("issued")

    # Identifier
    ro_crate_dataset["identifier"] = dataset.get("persistent_identifier")

    # Actors
    creators = []
    contributors = []
    publishers = []
    editors = []
    holders = []
    added_to_graph = {}
    for actor in dataset.get("actors", []):
        person = actor.get("person")
        org = actor.get("organization")
        if person:
            id = generate_ro_crate_id(get_first_key_value(person, [ "external_identifier", "id" ]))
            if org:
                orgid = generate_ro_crate_id(get_first_key_value(org, [ "url", "id" ]))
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
                ro_crate_graph.append({
                    "@id": id,
                    "@type": "Person",
                    "name": person.get("name"),
                    "affiliation": affiliation
                })
                added_to_graph[id] = True
            if affiliation and not added_to_graph.get(orgid):
                ro_crate_graph.append({
                    "@id": orgid,
                    "@type": "Organization",
                    "name": get_lang_string(org.get("pref_label"))
                })
                added_to_graph[orgid] = True
    ro_crate_dataset["creator"] = creators[0] if creators and len(creators) == 1 else (creators or None)
    ro_crate_dataset["contributor"] = contributors[0] if contributors and len(contributors) == 1 else (contributors or None)
    ro_crate_dataset["publisher"] = publishers[0] if publishers and len(publishers) == 1 else (publishers or None)
    ro_crate_dataset["editor"] = editors[0] if editors and len(editors) == 1 else (editors or None)
    ro_crate_dataset["copyrightHolder"] = holders[0] if holders and len(holders) == 1 else (holders or None)

    # Keywords
    ro_crate_dataset["keywords"] = dataset.get("keyword")

    # Field of Science
    audiences = []
    added_to_graph = {}
    for field in dataset.get("field_of_science", []):
        id = generate_ro_crate_id(get_first_key_value(field, [ "url", "id" ]))
        audiences.append({ "@id": id })
        if not added_to_graph.get(id): 
            ro_crate_graph.append({
                "@id": id,
                "@type": "Audience",
                "description": get_lang_string(field.get("description")),
                "name": get_lang_string(field.get("pref_label"))
            })
    ro_crate_dataset["audience"] = audiences[0] if audiences and len(audiences) == 1 else (audiences or None)

    # Themes
    themes = []
    added_to_graph = {}
    for theme in dataset.get("theme", []):
        id = generate_ro_crate_id(get_first_key_value(theme, [ "url", "id" ]))
        themes.append({ "@id": id })
        if not added_to_graph.get(id): 
            ro_crate_graph.append({
                "@id": id,
                "@type": "Topic",
                "name": get_lang_string(theme.get("pref_label"))
            })
    ro_crate_dataset["about"] = themes[0] if themes and len(themes) == 1 else (themes or None)

    # Spatial coverage
    locations = []
    added_to_graph = {}
    for spatial in dataset.get("spatial", []):
        ref = spatial.get("reference", {})
        id = generate_ro_crate_id(ref.get("url") or generate_local_graph_id())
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
        ro_crate_graph.append(place_entity)

        if geo:
            ro_crate_graph.append(geo)
    ro_crate_dataset["contentLocation"] = locations[0] if locations and len(locations) == 1 else (locations or None)

    # Temporal coverage
    periods = []
    for temporal in dataset.get("temporal", []):
        start = temporal.get("start_date")
        if start:
            end = temporal.get("end_date", "..")
            periods.append(f"{start}/{end}")
    ro_crate_dataset["temporalCoverage"] = periods

    # NOTE: The following Metax dataset properties are ignored (at least for now):
    # data_catalog
    # language
    # infrastructure
    # other_identifiers
    # provenance
    # remote_resources
    # metadata_owner

    # Add files in dataset_files to hasPart and graph
    for file in dataset_files:
        id = generate_ro_crate_id(f"dataset/{file["pathname"].lstrip("/")}")
        ro_file = {
            "@id": id,
            "@type": "File",
            "contentSize": file["size"],
            "sha256": file["checksum"].replace("sha256:", "")
        }
        ro_crate_dataset["hasPart"].append({ "@id": id })
        ro_crate_graph.append(ro_file)

    # Construct RO-Crate object
    ro_crate = {
        "@context": [
            "https://w3id.org/ro/crate/1.1/context",
            {
                # RO-Crate File is an alias of Schema.org MediaObject and sha256 is a supported
                # property of MediaObject, but roc-validator does not allow any properties which
                # are not explicitly defined in the RO-Crate context, so we need to add the sha256
                # property explicitly to the context here to keep the validator happy.
                "sha256": "https://schema.org/sha256",
                # The "wkt" property for defining the content location GeoShape is not included
                # in either the RO-Crate context nor Schema.org vocabulary, so we reference the
                # property definition in the OpenGIS ontology (isn't JSON-LD nice).
                "wkt": "http://www.opengis.net/ont/geosparql#asWKT",
                # We use rdfs:seeAlso to relate suomi.fi URL denoted licenses to their canonical URls
                "seeAlso": "http://www.w3.org/2000/01/rdf-schema#seeAlso"
            }
        ],
        "@graph": ro_crate_graph
    }

    purge_none_values(ro_crate)

    return ro_crate, ro_crate_dataset


def add_missing_ro_crate_files(content_directory: str, ro_crate: dict, ro_crate_dataset: dict):
    """
    Crawls the files and folders in content_directory, ignoring the immediate
    child directory 'dataset', and finds all files that should be registered
    as RO-Crate File entities (excluding data files) and ignoring any existing
    ro-crate-metadata.json file (though shouldn't exist yet).
    """

    if not os.path.isdir(content_directory):
        raise Exception(f"No such content directory: {content_directory}")

    content_directory = os.path.abspath(content_directory)

    supporting_resources = {
        "@id": "#dataset_package_resources",
        "@type": "CreativeWork",
        "name": "Dataset Package Resources",
        "description": "Files which are part of the dataset package resources are not part of the core dataset produced by the attributed contributors, but are metadata, package documentation, validation utilities, and other supporting resources which facilitate the distribution and consumption of the dataset content.",
        "license": { "@id": "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0" },
        "hasPart": []
    }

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

            # Exclude the ro-crate-metadata.json file itself and empty strings
            if not relative_pathname or relative_pathname == 'ro-crate-metadata.json':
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

            id = generate_ro_crate_id(relative_pathname)

            ro_file = {
                "@id": id,
                "@type": "File",
                "contentSize": size,
                "sha256": checksum.replace("sha256:", "")
            }
            if relative_pathname == "validate.sh":
                ro_file["license"] = { "@id": "https://www.gnu.org/licenses/agpl-3.0.html" }
            ro_crate["@graph"].append(ro_file)
            supporting_resources["hasPart"].append({ "@id": id })
    ro_crate["@graph"].append(supporting_resources)


def get_pref_label(pref_label_obj: Dict[str, Any], lang: str) -> Optional[str]:
    if not pref_label_obj:
        return None
    if isinstance(pref_label_obj, dict):
        if lang in pref_label_obj:
            return pref_label_obj[lang]
        if "en" in pref_label_obj:
            return pref_label_obj["en"]
        for v in pref_label_obj.values():
            if isinstance(v, str) and v:
                return v
    return None


def convert_iso_timestamp_to_date(s: Optional[str]) -> str:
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


def extract_template_values_from_dataset(dataset: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
    """
    Return a dict of label and value strings to be injected into a template.
    """
    values_by_lang = {
        "en": {
            "details": "Dataset Details",
            "identifier": "Identifier",
            "dataset_id": "Dataset Identifier",
            "description": "Description",
            "version": "Version",
            "published": "Published",
            "access": "Access",
            "license": "License",
            "keywords": "Keywords",
            "fields": "Fields of Science",
            "subject_headings": "Subject Headings",
            "catalog_publisher": "Catalog Publisher",
            "ministry_of_education": "Ministry of Education, Finland",
            "creators": "Creators",
            "contributors": "Contributors",
            "publisher": "Publisher",
            "curator": "Curator",
            "rights_holder": "Rights Holder",
            "files": "Files",
            "files_none": "No file information available",
            "metadata_owner": "Metadata Owner",
            "total_files": "Total Files",
            "total_size": "Total Size",
            "temporal_coverage": "Temporal Coverage",
            "spatial_coverage": "Spatial Coverage",
        },
        "fi": {
            "details": "Aineiston tiedot",
            "identifier": "Tunniste",
            "dataset_id": "Aineiston tunniste",
            "description": "Kuvaus",
            "version": "Versio",
            "published": "Julkaistu",
            "modified": "Viimeksi muokattu",
            "access": "Saatavuus",
            "license": "Lisenssi",
            "keywords": "Avainsanat",
            "fields": "Tieteenalat",
            "subject_headings": "Aiheasiasanat",
            "catalog_publisher": "Katalogin julkaisija",
            "ministry_of_education": "Opetus- ja Kulttuuriministeriö, Suomi",
            "creators": "Tekijät",
            "contributors": "Avustajat",
            "publisher": "Julkaisija",
            "curator": "Kuratoija",
            "rights_holder": "Oikeudenhaltija",
            "files": "Tiedostot",
            "files_none": "Tiedostotietoja ei saatavilla",
            "metadata_owner": "Metatietojen omistaja",
            "total_files": "Kokonaistiedostot",
            "total_size": "Kokonaiskoko",
            "temporal_coverage": "Ajallinen kattavuus",
            "spatial_coverage": "Alueellinen kattavuus",
        },
        "sv": {
            "details": "Datasetsdetaljer",
            "identifier": "Identifierare",
            "dataset_id": "Dataset Identifierare",
            "description": "Beskrivning",
            "version": "Version",
            "published": "Publicerad",
            "modified": "Senast Ändrad",
            "access": "Tillgänglighet",
            "license": "Licens",
            "keywords": "Nyckelord",
            "fields": "Vetenskapsområden",
            "subject_headings": "Ämnesrubriker",
            "catalog_publisher": "Katalogutgivare",
            "ministry_of_education": "Utbildnings- och Kulturministeriet, Finland",
            "creators": "Upphovsmän",
            "contributors": "Medverkande",
            "publisher": "Utgivare",
            "curator": "Kurator",
            "rights_holder": "Rättighetsinnehavare",
            "files": "Filer",
            "files_none": "Ingen filinformation tillgänglig",
            "metadata_owner": "Metadataägare",
            "total_files": "Total Filer",
            "total_size": "Total Storlek",
            "temporal_coverage": "Tidsmässig Täckning",
            "spatial_coverage": "Rumslig Täckning",
        },
    }

    # Get specified language labels, defaulting to "en"
    labels = values_by_lang.get(lang, values_by_lang["en"])

    # Prefix all labels with 'label_' and use that as the initial returned dict
    values: Dict[str, Any] = {f"lang_{k}": v for k, v in labels.items()}

    # Extract id, title, description, and publication details
    dataset_id = dataset.get("id", "")
    title_obj = dataset.get("title", {})
    if isinstance(title_obj, dict):
        title = title_obj.get(lang) or title_obj.get("en") or next(iter(title_obj.values()), "Untitled dataset")
    else:
        title = str(title_obj or "Untitled dataset")
    desc_obj = dataset.get("description") or {}
    description = desc_obj.get(lang) or desc_obj.get("en") or ""
    pid = dataset.get("persistent_identifier", "") or dataset.get("id", "")
    version = dataset.get("version") or ""
    if not version and isinstance(dataset.get("dataset_versions"), list) and dataset["dataset_versions"]:
        version = dataset["dataset_versions"][0].get("version", version)
    published = convert_iso_timestamp_to_date(dataset.get("issued") or dataset.get("created"))

    # Extract access rights
    access_rights = dataset.get("access_rights", {})
    access_type = access_rights.get("access_type", {})
    access_rights_label = get_pref_label(access_type.get("pref_label"), lang) or access_type.get("url") or "Unknown"
    access_rights_url = access_type.get("url")
    if access_rights_url:
        access_rights_snippet = f'<a href="{access_rights_url}" target="_blank">{access_rights_label}</a>'
    else:
        access_rights_snippet = {access_rights_label}

    # Extract license(s)
    licenses = []
    for license in access_rights.get("license", []):
        license_details = {
            "name": get_pref_label(license.get("pref_label"), lang) or license.get("url") or None,
            "url": license.get("url")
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
                    "name": get_pref_label(org.get("pref_label"), lang) or org.get("url") or None,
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
    fs = dataset.get("fileset") or {}
    total_files = fs.get("total_files_count")
    total_size = convert_bytes_to_human_friendly_string(fs.get("total_files_size", 0))

    # Extract fields of science
    fields = []
    for field in dataset.get("field_of_science", []):
        details = {
            "name": get_pref_label(field.get("pref_label"), lang) or field.get("url") or None,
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
            "name": get_pref_label(theme.get("pref_label"), lang) or theme.get("url") or None,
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
            "name": get_pref_label(ref.get("pref_label"), lang) or spatial.get("geographic_name") or spatial.get("full_address") or None,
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

    # Extend the initial 'label_' values with dataset derived values
    values.update({
        "id": dataset_id,
        "lang": lang,
        "title": title,
        "description": description,
        "pid": pid,
        "version": version,
        "published": published,
        "access_rights": access_rights_snippet,
        "metadata_owner": metadata_owner,
        "total_files": total_files,
        "total_size": total_size,
        "licenses": license_snippet,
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
        "current_year": datetime.utcnow().year
    })

    return values


def add_file_pathnames_to_template_values(values: dict, dataset_files: list) -> dict:
    """
    Add an array of file pathname strings from the given file metadata objects
    to the provided values dict under key 'file_pathnames'.

    Args:
        values (dict): The dictionary to update (for Jinja2 template context).
        dataset_files (list): A list of file metadata dicts, each with a 'pathname' key.

    Returns:
        dict: The updated values dict with 'file_pathnames' added.
    """

    if not isinstance(values, dict):
        raise TypeError("values must be a dictionary")
    if not isinstance(dataset_files, list):
        raise TypeError("files must be a list")

    pathnames = sorted(
        f["pathname"]
        for f in dataset_files
        if isinstance(f, dict) and "pathname" in f
    )

    values["file_pathnames"] = pathnames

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
            os.chmod(dirpath, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR |
                               stat.S_IRGRP | stat.S_IXGRP)
        except Exception as e:
            print(f"Warning: could not update directory {dirpath}: {e}")

        # Fix file children
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                os.chown(path, uid, gid)
                os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP)
            except Exception as e:
                print(f"Warning: could not update file {path}: {e}")


def generate_dataset_share(dataset_id: str, force: bool = False):

    try:

        root = get_required_env_var("ROOT")
        appsupport_root = get_required_env_var("APPSUPPORT_ROOT")
        download_cache_root = get_required_env_var("DOWNLOAD_CACHE_DIR")
        dataset_shares_root = os.path.join(download_cache_root, "dataset-shares")
        ida_data_root = get_required_env_var("IDA_DATA_ROOT")
        dataset_id = get_required_env_var("DATASET_ID")

        if not os.path.exists(download_cache_root):
            raise Exception(f"Download cache root directory {download_cache_root} does not exist")

        if not os.path.exists(ida_data_root):
            raise Exception(f"IDA data root directory {ida_data_root} does not exist")

        if not os.path.exists(dataset_shares_root):
            os.makedirs(dataset_shares_root, exist_ok=True)
            fix_permissions(dataset_shares_root)

        dataset_share_root = f"{download_cache_root}/dataset-shares/{dataset_id}"

        if os.path.exists(dataset_share_root):
            if os.environ.get("FORCE", 0) == 0:
                raise Exception(f"Dataset share directory {dataset_share_root} already exists and generation not forced")
            shutil.rmtree(dataset_share_root)

        sys.stdout.write("Verifying dataset exists, is not deprecated, and has files in IDA ...\n")

        dataset = None

        try:
            result = subprocess.run([f"{appsupport_root}/fetch-dataset", str(dataset_id)], check=True, capture_output=True, text=True)
            dataset = json.loads(result.stdout)
        except:
            pass

        if not dataset:
            raise Exception("The specified dataset does not exist")

        template_values_en = extract_template_values_from_dataset(dataset, 'en')
        template_values_fi = extract_template_values_from_dataset(dataset, 'fi')
        template_values_sv = extract_template_values_from_dataset(dataset, 'sv')

        download_host = get_required_env_var('DOWNLOAD_HOST')
        template_values_en['download_host'] = download_host
        template_values_fi['download_host'] = download_host
        template_values_sv['download_host'] = download_host

        generated = new_timestamp()
        template_values_en['generated'] = generated
        template_values_fi['generated'] = generated
        template_values_sv['generated'] = generated

        try:
            result = subprocess.run([f"{appsupport_root}/fetch-dataset", str(dataset_id), '--datacite'], check=True, capture_output=True, text=True)
        except:
            pass

        if result and result.returncode == 0:
            datacite = result.stdout
        else:
            datacite = None

        if dataset.get("state") != "published":
            raise Exception("The specified dataset is not published")

        fileset = dataset.get("fileset")

        if not fileset:
            raise Exception("The specified dataset does not have any files")

        if fileset.get("storage_service") != "ida":
            raise Exception("The specified dataset does not have its files stored in IDA")

        project = fileset.get("csc_project")

        if not project:
            raise Exception("The specified dataset does not have a CSC project associated with it")

        sys.stdout.write("Verifying project exists ...\n")

        frozen_area_root = f"{ida_data_root}/{PROJECT_USER_PREFIX}{project}/files/{project}"

        sys.stdout.write("Mirroring dataset files ...\n")
        result = subprocess.run([f"{appsupport_root}/fetch-dataset-files", str(dataset_id)], check=True, capture_output=True, text=True)
        dataset_files = json.loads(result.stdout)
        sys.stdout.write(f"Dataset file count: {len(dataset_files)}\n")
        mirror_dataset_files(dataset_id, dataset_files, frozen_area_root, dataset_share_root)

        if datacite:
            sys.stdout.write(f"Adding datacite metadata file ...\n")
            create_output_file(f"{dataset_share_root}/datacite.xml", datacite)

        sys.stdout.write(f"Adding shared resources ...\n")
        link_shared_file(f"{dataset_share_root}/documentation/css/style.css", f"{root}/guide/css/style.css")
        link_shared_file(f"{dataset_share_root}/documentation/img/fairdata-logo.svg", f"{root}/guide/img/fairdata-logo.svg")
        link_shared_file(f"{dataset_share_root}/documentation/Dataset_Package_Guide_en.html", f"{root}/guide/Dataset_Package_Guide_en.html")
        link_shared_file(f"{dataset_share_root}/documentation/Dataset_Package_Guide_fi.html", f"{root}/guide/Dataset_Package_Guide_fi.html")
        link_shared_file(f"{dataset_share_root}/documentation/Dataset_Package_Guide_sv.html", f"{root}/guide/Dataset_Package_Guide_sv.html")
        link_shared_file(f"{dataset_share_root}/documentation/Dataset_Download_Guide_en.html", f"{root}/guide/Dataset_Download_Guide_en.html")
        link_shared_file(f"{dataset_share_root}/documentation/Dataset_Download_Guide_fi.html", f"{root}/guide/Dataset_Download_Guide_fi.html")
        link_shared_file(f"{dataset_share_root}/documentation/Dataset_Download_Guide_sv.html", f"{root}/guide/Dataset_Download_Guide_sv.html")
        link_shared_file(f"{dataset_share_root}/README.html", f"{appsupport_root}/lib/static/README.html")
        link_shared_file(f"{dataset_share_root}/validate.sh", f"{appsupport_root}/lib/static/validate.sh")
        make_executable(f"{appsupport_root}/lib/static/validate.sh")

        sys.stdout.write(f"Generating documentation files ...\n")
        create_file_from_template(template_values_en, f"{dataset_share_root}/documentation/README_en.html", f"{appsupport_root}/lib/templates/README_en.html")
        create_file_from_template(template_values_fi, f"{dataset_share_root}/documentation/README_fi.html", f"{appsupport_root}/lib/templates/README_fi.html")
        create_file_from_template(template_values_sv, f"{dataset_share_root}/documentation/README_sv.html", f"{appsupport_root}/lib/templates/README_sv.html")
        create_file_from_template(template_values_en, f"{dataset_share_root}/documentation/Download_Service_API.html", f"{appsupport_root}/lib/templates/Download_Service_API.html")

        sys.stdout.write(f"Generating RO-Crate ...\n")
        template_values_en = add_file_pathnames_to_template_values(template_values_en, dataset_files)
        ro_crate, ro_crate_dataset = convert_metax_to_rocrate(dataset, dataset_files)
        add_missing_ro_crate_files(f"{dataset_share_root}", ro_crate, ro_crate_dataset)
        # Produce canonical alphanumeric ordering of hasPart and graph arrays, but keeping ro-crate-metadata.json
        # and the root Dataset objects at the start of the graph, to align better with common practice
        priority_order = ["ro-crate-metadata.json", "./", "./dataset/"]
        def ro_crate_sort_key(obj):
            # Give priority: 0 for metadata, 1 for dataset root, 2+ for everything else
            if obj["@id"] in priority_order:
                return (priority_order.index(obj["@id"]), "")
            else:
                return (2, obj["@id"])
        ro_crate["@graph"].sort(key=ro_crate_sort_key)
        ro_crate_dataset["hasPart"].sort(key=lambda x: x["@id"])
        ro_crate_serialization = serialize_json(ro_crate)
        create_output_file(f"{dataset_share_root}/ro-crate-metadata.json", ro_crate_serialization)

        sys.stdout.write(f"Fixing permissions ...\n")
        fix_permissions(dataset_share_root)

        sys.stdout.write(f"Validating RO-Crate...\n")
        # Validate ro-crate per https://rocrate-validator.readthedocs.io/en/latest/3_usage_api/
        # If validation fails, the dataset share won't be available for use, as no README.html file will be created.
        settings = services.ValidationSettings(
            rocrate_uri=dataset_share_root,
            profile_identifier='ro-crate-1.1',
            requirement_severity=models.Severity.REQUIRED,
        )
        result = services.validate(settings)
        if result.has_issues():
            for issue in result.get_issues():
                sys.stderr.write(f"Detected RO-Crate {issue.severity.name} issue with check \"{issue.check.identifier}\": {issue.message}\n")
            raise Exception("RO-Crate is invalid!")

        # NOTE: the 'ro-crate-metadata.json.sha256' checksum file is the very last file added to the dataset share and is used
        # as a sentinel file, indicating that the dataset share generation is complete and ready for consumption by users.
        sys.stdout.write(f"Generating RO-Crate checksum...\n")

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

        sys.stdout.write(f"Dataset share: {dataset_share_root}\n")

    except BaseException as e:
        sys.stderr.write("Error: %s\n" % e)
        exit(1)
