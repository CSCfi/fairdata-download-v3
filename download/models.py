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

from typing import Annotated, Literal
from pydantic import BaseModel, HttpUrl, StringConstraints, Field


# === Types ===


DATASET_ID_PATTERN = r'^[a-z0-9]+(-[a-z0-9]+)*$'
DATASET_ID_EXAMPLE = "18999f09-64d0-449d-8abd-83951da3019a"
DatasetId = Annotated[str, StringConstraints(pattern=DATASET_ID_PATTERN), Field(examples=[DATASET_ID_EXAMPLE])]

SIMPLE_TOKEN_PATTERN = r'^[a-z0-9]+$'
SIMPLE_TOKEN_EXAMPLE = "j8d851"
SimpleToken = Annotated[str, StringConstraints(pattern=SIMPLE_TOKEN_PATTERN), Field(examples=[SIMPLE_TOKEN_EXAMPLE])]

BASE62_TOKEN_PATTERN = r'^[a-zA-Z0-9]+$'
BASE62_TOKEN_EXAMPLE = "3fV00CQETy1ZcfgveKcoKLujNst2kCF6vJfClr6uXWmptQCLNpHWKEBu8VJFMsIIx"
Base62Token = Annotated[str, StringConstraints(pattern=BASE62_TOKEN_PATTERN), Field(examples=[BASE62_TOKEN_EXAMPLE])]

RELATIVE_PATHNAME_PATTERN = r'^([^/][^\x00]+)*$'
RELATIVE_PATHNAME_EXAMPLE = "/2025/10/results/run11.csv"
RelativePathname = Annotated[str, StringConstraints(pattern=RELATIVE_PATHNAME_PATTERN), Field(examples=[RELATIVE_PATHNAME_EXAMPLE])]

TIMESTAMP_PATTERN = r'^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])T([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])Z$'
TIMESTAMP_EXAMPLE = "2025-10-31T11:21:03Z"
Timestamp = Annotated[str, StringConstraints(pattern=TIMESTAMP_PATTERN), Field(examples=[TIMESTAMP_EXAMPLE])]

MAX_STRING_VALUE_LENGTH = 4096
String = Annotated[str, StringConstraints(max_length=MAX_STRING_VALUE_LENGTH)]


# === Controlled value sets ===


BooleanString = Literal["true", "false", ""]
Platform = Literal["windows", "macos", "linux", "other", ""]
Language = Literal["en", "fi", "sv", ""]


# === Models ===


class Authorize_POST(BaseModel):
    dataset_id: DatasetId
    scope: RelativePathname | None = None
    access_id: SimpleToken | None = None
    access_token: Base62Token | None = None


class Authorization(BaseModel):
    dataset_id: DatasetId
    scope: RelativePathname | None = Field(
        default=None,
        json_schema_extra={"example": ""}
    )
    access_id: SimpleToken
    access_token: Base62Token
    lifespan: int = Field(
        json_schema_extra={"example": "7"}
    )
    expires: Timestamp
    download_url: String
    curl: String
    wget: String
    rclone_ls: String
    rclone_copy: String
    rclone_mount: String
    windows_mount_en: String
    windows_mount_fi: String
    windows_mount_sv: String
    macos_mount_en: String
    macos_mount_fi: String
    macos_mount_sv: String
    linux_mount_en: String
    linux_mount_fi: String
    linux_mount_sv: String


class Validate_POST(BaseModel):
    access_id: SimpleToken
    access_token: Base62Token
