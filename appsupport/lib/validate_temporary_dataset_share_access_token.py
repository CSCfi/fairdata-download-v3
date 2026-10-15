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

import os
import sys
import logging
import time

# Setup logging before importing core methods

logging.Formatter.converter = time.gmtime
log_file = "/var/log/fairdata-download-v3/download.log"
handlers = []

if os.path.exists(os.path.dirname(log_file)):
    try:
        handlers.append(logging.FileHandler(log_file))
    except PermissionError:
        pass  # Fail gracefully if service not running and no log file

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s download %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
    handlers=handlers
)


from download.core import get_required_env_var, validate_temporary_dataset_share_access_token


def main():

    try:

        access_id = get_required_env_var("ACCESS_ID")
        access_token = get_required_env_var("ACCESS_TOKEN")

        try:
            expiration = validate_temporary_dataset_share_access_token(access_id, access_token)
        except Exception:
            print("Error: Invalid or expired token", file=sys.stderr)
            sys.exit(1)

        print(expiration)

    except BaseException as e:
        print("Error: Failed to validate temporary dataset share access token: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

