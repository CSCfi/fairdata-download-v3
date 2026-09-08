#!/usr/bin/env bash
# ----------------------------------------------------------------------------------
# Copyright (C) 2026 CSC - IT Center for Science Ltd.
#
# This program is free software: you can redistribute it and/or modify it under the
# terms of the GNU Affero General Public License as published by the Free Software
# Foundation, either version 3 of the License, or (at your option) any later version.
# See https://www.gnu.org/licenses/agpl-3.0.html
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public
# License for more details.
#
# @author CSC - IT Center for Science Ltd., Espoo Finland <servicedesk@csc.fi>
# @license GNU Affero General Public License, version 3
# @link https://www.csc.fi/
# ----------------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "$0")"; pwd)"
USER_NAME=$(whoami)

NORMALIZED_PATH="$(echo "$SCRIPT_DIR" | sed 's:/*$::' | tr '[:upper:]' '[:lower:]')"
if command -v sha256sum >/dev/null 2>&1; then
    BASE_ID="$(echo -n "$NORMALIZED_PATH" | sha256sum | cut -c1-12)"
else
    BASE_ID="$(echo -n "$NORMALIZED_PATH" | shasum -a 256 | cut -c1-12)"
fi

LOG_FILE="/tmp/${USER_NAME}_${BASE_ID}_api.log"
PID_FILE="/tmp/${USER_NAME}_${BASE_ID}_api.pid"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null; then
        echo "Stopping API service (PID: $PID) ..."
        kill "$PID"
        sleep 1
        rm -f "$PID_FILE"
        echo "API service stopped."
    else
        echo "Process $PID not found. Cleaning stale PID file."
        rm -f "$PID_FILE"
    fi
else
    echo "No running API detected for this dataset/user."
fi

# Clean any residual log file
if [ -f "$LOG_FILE" ]; then
    rm -f "$LOG_FILE"
fi

