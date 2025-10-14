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

from typing import Optional, NewType
from pydantic import AnyUrl, BaseModel, Field, constr


MAX_STRING_VALUE_LENGTH=1000


# === Types ===


ConstrainedDatasetId = constr(regex=r'^[a-z0-9]+(-[a-z0-9]+)*$')
ConstrainedSimpleToken = constr(regex=r'^[a-z0-9]+$')
ConstrainedBase62Token = constr(regex=r'^[a-zA-Z0-9]+$')
ConstrainedTimestamp = constr(regex=r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')
ConstrainedPathname = constr(regex=r'^(/[^\x00]+)*$')
ConstrainedString = constr(max_length=MAX_STRING_VALUE_LENGTH)

DatasetId = NewType("DatasetId", ConstrainedDatasetId)
SimpleToken = NewType("SimpleToken", ConstrainedSimpleToken)
Base62Token = NewType("Base62Token", ConstrainedBase62Token)
Timestamp = NewType("Timestamp", ConstrainedTimestamp)
Pathname = NewType("Pathname", ConstrainedPathname)
String = NewType("String", ConstrainedString)
Url = AnyUrl


# === Models ===


class Authorize_POST(BaseModel):
    dataset_id: DatasetId = Field(..., example="18999f09-64d0-449d-8abd-83951da3019a")
    scope: Optional[Pathname] = Field(default=None, example="/data/xyz")
    share_id: Optional[SimpleToken] = Field(default=None, example="j8d851")
    share_token: Optional[Base62Token] = Field(default=None, example="3fV00CQETy1ZcfgveKcoKLujNst2kCF6vJfClr6uXWmptQCLNpHWKEBu8VJFMsIIx")


class Authorization(BaseModel):
    dataset_id: DatasetId = Field(..., example="18999f09-64d0-449d-8abd-83951da3019a")
    scope: Optional[Pathname] = Field(default=None, example="")
    share_id: SimpleToken = Field(..., example="j8d851")
    share_token: Base62Token = Field(..., example="3fV00CQETy1ZcfgveKcoKLujNst2kCF6vJfClr6uXWmptQCLNpHWKEBu8VJFMsIIx")
    lifespan: int = Field(..., example=7)
    expires: Timestamp = Field(..., example="2025-10-31T00:00:00Z")
    download_url: Url = Field(..., example="https://download.fairdata.fi/download?share_id=j8d851&share_token=3fV00CQETy1ZcfgveKcoKLujNst2kCF6vJfClr6uXWmptQCLNpHWKEBu8VJFMsIIx")
    curl: String = Field(..., example="curl ...")
    wget: String = Field(..., example="wget ...")
    rclone_ls: String = Field(..., example="rclone ls ...")
    rclone_copy: String = Field(..., example="rclone copy ...")
    rclone_mount: String = Field(..., example="rclone mount ...")
    windows_mount_en: String = Field(..., example="...")
    windows_mount_fi: String = Field(..., example="...")
    windows_mount_sv: String = Field(..., example="...")
    macos_mount_en: String = Field(..., example="...")
    macos_mount_fi: String = Field(..., example="...")
    macos_mount_sv: String = Field(..., example="...")
    linux_mount_en: String = Field(..., example="...")
    linux_mount_fi: String = Field(..., example="...")
    linux_mount_sv: String = Field(..., example="...")
