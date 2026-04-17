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
from download.core import get_required_env_var, validate_temporary_dataset_share_token


def main():

    try:

        share_id = get_required_env_var("SHARE_ID")
        share_token = get_required_env_var("SHARE_TOKEN")

        try:
            expiration = validate_temporary_dataset_share_token(share_id, share_token)
        except Exception:
            print("Error: Invalid or expired token", file=sys.stderr)
            sys.exit(1)

        print(expiration)

    except Exception as e:
        print("Error: Failed to validate temporary dataset share token: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

