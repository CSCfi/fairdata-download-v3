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

from typing import Optional, Annotated
from pydantic import BaseModel, AnyUrl, StrictStr, Field

MAX_STRING_VALUE_LENGTH = 1000

# DatasetId   example="18999f09-64d0-449d-8abd-83951da3019a"
# SimpleToken example="j8d851"
# Base62Token example="3fV00CQETy1ZcfgveKcoKLujNst2kCF6vJfClr6uXWmptQCLNpHWKEBu8VJFMsIIx"
# Timestamp   example="2025-10-31T00:00:00Z"
# Pathname    example="/data/xyz"

# Types
DatasetId = Annotated[StrictStr, Field(pattern=r'^[a-z0-9]+(-[a-z0-9]+)*$')]
SimpleToken = Annotated[StrictStr, Field(pattern=r'^[a-z0-9]+$')]
Base62Token = Annotated[StrictStr, Field(pattern=r'^[a-zA-Z0-9]+$')]
Timestamp = Annotated[StrictStr, Field(pattern=r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')]
Pathname = Annotated[StrictStr, Field(pattern=r'^(/[^\x00]+)*$')]
String = Annotated[StrictStr, Field(max_length=MAX_STRING_VALUE_LENGTH)]
Url = AnyUrl

# Models
class Authorize_POST(BaseModel):
    dataset_id: DatasetId
    scope: Optional[Pathname] = None
    share_id: Optional[SimpleToken] = None
    share_token: Optional[Base62Token] = None

class Authorization(BaseModel):
    dataset_id: DatasetId
    scope: Optional[Pathname] = None
    share_id: SimpleToken
    share_token: Base62Token
    lifespan: int
    expires: Timestamp
    download_url: Url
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