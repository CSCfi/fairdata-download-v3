#!/usr/bin/env bash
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
# NOTE: When executed in a non-production enviroment, coverage data is collected
# for the service as part of the testing and QA process.
#--------------------------------------------------------------------------------

SERVICE_ROOT=$(dirname "$(realpath "$0")")
APPSUPPORT_ROOT="${SERVICE_ROOT}/appsupport"
SETTINGS_FILE="${SERVICE_ROOT}/settings.cfg"

if [[ -f "$SETTINGS_FILE" ]]; then
    # Export all variables defined in the settings file
    set -a
    source "$SETTINGS_FILE"
    set +a
else
    echo "Error: Missing settings file: $SETTINGS_FILE" >&2
    exit 1
fi

source "${SERVICE_ROOT}/venv/bin/activate"
trap "deactivate" EXIT

export FDWE_API
export FDWE_TOKEN
export ENVIRONMENT
export APPSUPPORT_ROOT

# Ensure UTF-8
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export PYTHONIOENCODING=utf-8

if [[ "$ENVIRONMENT" == "DEV" || "$ENVIRONMENT" == "TEST" || "$ENVIRONMENT" == "STAGING" ]]; then

    export COVERAGE_PROCESS_START="${SERVICE_ROOT}/.coveragerc"
    export COVERAGE_FILE="${SERVICE_ROOT}/.coverage/coverage"

    mkdir -p "${SERVICE_ROOT}/.coverage"

    exec python -m coverage run --rcfile="${SERVICE_ROOT}/.coveragerc" --parallel-mode $(which gunicorn) download.api:app \
        --workers 6 \
        --threads 1 \
        --worker-class uvicorn.workers.UvicornWorker \
        --bind unix:/run/fairdata-download-v3/fairdata-download-v3.sock \
        --access-logfile /dev/null \
        --error-logfile - \
        --timeout 300

else

    exec gunicorn download.api:app \
        --workers 6 \
        --threads 1 \
        --worker-class uvicorn.workers.UvicornWorker \
        --bind unix:/run/fairdata-download-v3/fairdata-download-v3.sock \
        --access-logfile /dev/null \
        --error-logfile - \
        --timeout 300

fi
