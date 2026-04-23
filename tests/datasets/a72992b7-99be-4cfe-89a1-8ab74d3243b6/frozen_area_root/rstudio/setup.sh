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

echo "Initializing local RStudio workspace ..."

# 1. Path Discovery
SOURCE_DIR="$(cd "$(dirname "$0")" && pwd)"               # ../rstudio
DATA_SRC="$(cd "$SOURCE_DIR/../data" && pwd 2>/dev/null)" # ../data
CURRENT_DIR="$(pwd)"

# 2. Ensure target directory is empty
FILES=$(ls -A "$CURRENT_DIR" 2>/dev/null)
if [ -n "$FILES" ]; then
    if [ "$FILES" != "setup.sh" ]; then
        echo "Error: Target directory is not empty ($CURRENT_DIR)."
        exit 1
    fi
fi

# 3. Create the mirrored directory structure
mkdir -p "rstudio"

# 4. Populate the subdirectory
shopt -s dotglob  
for item in "$SOURCE_DIR"/*; do
    filename=$(basename "$item")
    # Copy everything except the setup script itself into the new subfolder
    if [ "$filename" != "setup.sh" ]; then
        cp -R "$item" "rstudio/"
    fi
done
shopt -u dotglob  

# 5. Create the symbolic link to 'data/'
if [ -d "$DATA_SRC" ]; then
    echo "Linking data directory ..."
    ln -s "$DATA_SRC" "data"
fi

# 6. Final Status
if [ $? -eq 0 ]; then
    echo "Setup complete."
    echo "Local workspace:"
    echo "  $CURRENT_DIR/"
    echo "  ├── data/     (link -> $DATA_SRC)"
    echo "  └── rstudio/  (writable copy)"
else
    echo "Error encountered during setup."
    exit 1
fi

