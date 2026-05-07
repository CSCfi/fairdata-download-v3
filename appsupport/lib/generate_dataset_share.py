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
from download.core import get_required_env_var, generate_dataset_share


def main():

    try:

        dataset_id = get_required_env_var("DATASET_ID")

        force = False

        force_env = os.environ.get("FORCE")

        if force_env and force_env.lower() in ["1", "true", "yes"]:
            force = True

        generate_dataset_share(dataset_id, force)

    except Exception as e:
        print(f"Error: Failed to generate dataset share: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
