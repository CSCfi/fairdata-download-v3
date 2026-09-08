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

if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 not found."
    exit 1
fi

API_SCRIPT="api.py"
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

# Navigate to script directory to ensure relative paths to api.py work
cd "$SCRIPT_DIR"

# Check if already running
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null; then
        echo "API is already running (PID: $PID)."
        exit 0
    fi
fi

# Clean any residual log file
if [ -f "$LOG_FILE" ]; then
    rm -f "$LOG_FILE"
fi

echo "Starting API service ..."

# Launch using nohup
nohup python3 -u "$API_SCRIPT" $* > "$LOG_FILE" 2>&1 &

# Save PID to /tmp
echo $! > "$PID_FILE"

sleep 1
if ps -p $(cat "$PID_FILE") > /dev/null; then
    echo "API started. PID: $(cat $PID_FILE)"
else
    echo "API failed. Check $LOG_FILE"
    rm -f "$PID_FILE"
    exit 1
fi

echo "Initializing API service ..."
MAX_RETRIES=10
COUNT=0

while [ $COUNT -lt $MAX_RETRIES ]; do
    # Check if the "Local URL" line exists in the log
    URL_LINE=$(grep "Local URL:" "$LOG_FILE")
    
    if [ -n "$URL_LINE" ]; then
        echo "Log entries are being written to: $LOG_FILE"
        echo "$URL_LINE"
        exit 0
    fi
    
    sleep 0.5
    ((COUNT++))
done

echo "API started, but couldn't detect the URL in the log."
echo "Check $LOG_FILE for details."

