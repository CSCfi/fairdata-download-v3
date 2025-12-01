#!/usr/bin/env bash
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

SCRIPT_DIR=$(dirname "$(realpath "$0")")

SETTINGS_FILE="${SCRIPT_DIR}/settings.cfg"

if [[ -f "$SETTINGS_FILE" ]]; then
    # Export all variables defined in the settings file
    set -a
    source "$SETTINGS_FILE"
    set +a
else
    echo "Error: Missing settings file: $SETTINGS_FILE" >&2
    exit 1
fi

source "${SCRIPT_DIR}/venv/bin/activate"
trap "deactivate" EXIT

exec gunicorn download.api:app \
    --workers 6 \
    --threads 1 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind unix:/run/fairdata-download-v2/fairdata-download-v2.sock \
    --access-logfile - \
    --error-logfile - \
    --timeout 300

