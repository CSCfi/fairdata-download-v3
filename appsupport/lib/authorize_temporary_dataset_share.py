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
import json
from download.core import authorize_temporary_dataset_share


def main():

    try:

        dataset_id = os.environ.get("DATASET_ID")
        scope = os.environ.get("SCOPE")
        share_id = os.environ.get("SHARE_ID")
        share_token = os.environ.get("SHARE_TOKEN")
        lifespan_env = os.environ.get("LIFESPAN")

        if lifespan_env:
            lifespan = int(lifespan_env)
        else:
            lifespan = None

        authorization = authorize_temporary_dataset_share(dataset_id, scope, share_id, share_token, lifespan)

        if os.environ.get("JSON_OUTPUT", "false").lower() == "true":
            print(json.dumps(authorization, indent=4))
        else:
            print(f"{dataset_id} {authorization.get('share_id')} {authorization.get('share_token')} {authorization.get('expires')}")

    except Exception as e:
        print(f"Error: Failed to authorize temporary dataset share: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

