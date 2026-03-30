#!/usr/bin/env bash
# ----------------------------------------------------------------------------------
# Copyright (C) 2025 CSC - IT Center for Science Ltd.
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
# Validate the dataset package content using file manifest details contained in
# the ro-crate-metadata.json and ro-crate-metadata.json.sha256 files.
#
# Reports only problems:
# - MISSING: files listed in the manifest but not found in the package content
# - FAIL:    size or checksum mismatch between manifest and file on disk
# - EXTRA:   files present in the dataset package space but not in the manifest
#
# This script is intended to be highly portable and compatible with most flavors
# of Linux, including Windows Subsystem for Linux, as well as with MacOS/Darwin.
#
# Run in the root of the dataset package, using the command:
#     bash validate.sh
# ----------------------------------------------------------------------------------

OS_TYPE=$(uname)

# Determine Bash version and decide whether to use associative arrays for better performance
USE_ASSOC_ARRAYS=0
if [ "${BASH_VERSINFO:-0}" -ge 4 ]; then
    USE_ASSOC_ARRAYS=1
else
    echo "
*** Warning: Bash version < 4 detected ($BASH_VERSION)
*** This script may fail or run slowly on very large datasets when using
*** older versions of Bash. Consider upgrading to version 4 or higher." >&2
fi

VALIDATION_DIR="$( cd -- "$( dirname -- "$0" )" &> /dev/null && pwd )"

# Check if dataset package is read-only mounted share, and if so, exit with message

OS_TYPE=$(uname)

is_mounted=0

if [ "$OS_TYPE" = "Darwin" ]; then
    # macOS
    if [[ "$VALIDATION_DIR" == /Volumes/* ]]; then
        is_mounted=1
    else
        # Non-/Volumes mounts: just check if writable, assume if not writable, is mounted
        if [ ! -w "$VALIDATION_DIR" ]; then
            is_mounted=1
        fi
    fi
else
    # Linux
    if mountpoint -q "$VALIDATION_DIR"; then
        mount_opts=$(mount | grep " on $VALIDATION_DIR " | awk -F'[(|)]' '{print $2}')
        if echo "$mount_opts" | grep -qw "ro"; then
            is_mounted=1
        fi
    else
        # Not a mountpoint, check writability as fallback, assume if not writable, is mounted
        if [ ! -w "$VALIDATION_DIR" ]; then
            is_mounted=1
        fi
    fi
fi

if [ "$is_mounted" -eq 1 ]; then
    if [ "$FORCE_VALIDATION" != "true" ]; then
        echo "Dataset package validation does not need to be run on read-only mounted dataset package shares"
        exit 1
    fi
fi

MANIFEST_FILE="$VALIDATION_DIR/ro-crate-metadata.json"

if [ ! -f "$MANIFEST_FILE" ]; then
    echo "Error: The file $MANIFEST_FILE does not exist" >&2
    exit 1
fi

cd "$VALIDATION_DIR" || {
    echo "Error: Unable to change to directory $VALIDATION_DIR" >&2
    exit 1
}

# Utility function for mapping JSON "@id" value string to valid filesystem pathname string
decode_ro_crate_file_id() {
    # URL escaped character Decoding (%25, %20, etc.)
    local urldecoded
    urldecoded=$(printf "%b" "$(echo "$1" | sed 's/%\([0-9A-Fa-f]\{2\}\)/\\x\1/g')")

    # Cleanup any remaining JSON/System escapes
    echo "$urldecoded" | \
        # Decode escaped double quote: replace \" with "
        sed 's/\\"/\"/g' | \
        # Decode escaped forward slash: replace \/ with /
        sed 's/\\\//\//g' | \
        # Decode escaped tabs: replace \t with actual tab character 
        sed $'s/\\\\t/\t/g' | \
        # Strip escaped control characters (newline, carriage return, form feed, backspace)
        sed 's/\\[nrfb]//g' | \
        # Decode escaped literal backslash: replace \\ with \
        sed 's/\\\\/\\/g' | \
        # Strip any initial and final spaces
        sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' | \
        # Delete all other control characters (literal newline, carriage return, form feed, backspace, null bytes, etc.)
        tr -d '[:cntrl:]'
}   

# Choose appropriate hashing command
if [ "$OS_TYPE" = "Darwin" ]; then
    HASHCMD="shasum -a 256"
else
    HASHCMD="sha256sum"
fi

echo
echo "Package content:  $VALIDATION_DIR"
echo "Package manifest: $MANIFEST_FILE"
echo
echo "Using $HASHCMD"
echo "Validating the manifest ..."

# Validate manifest file
calc=$($HASHCMD "$MANIFEST_FILE" | awk '{print $1}')
hash=$(cat "$MANIFEST_FILE.sha256")
if [ "$calc" != "$hash" ]; then
    echo "The package manifest file is corrupted! Aborting" >&2
    exit 1
fi

echo "Validating all files listed in the manifest ..."

# Initialize counters
FILES=0
VALIDATED=0
MISSING=0
INVALID=0
EXTRA=0
UNEXPECTED=0
ERRORS=0

# Initialize manifest tracking variables
if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
    declare -A manifest_files
else
    manifest_files_string=""
fi

# We first prune the canonicalized ro-crate-metadata.json file by only selecting the needed
# attribute lines corresponding to file descriptions, grouping them into individual lines
# per file description, from which it is straightforward to extract the relevant attribute
# values. It would of course be far cleaner to use jq or some other more specialized tool,
# but we do not want to impose any requirements to install any non-native utilities, so we
# achieve the needed end result using standard Posix commands.

file_details=$(grep -E '^ {12}"(@id|@type|contentSize|sha256)"' "$MANIFEST_FILE" | \
               tr '\n' ' ' | \
               sed 's/ "@id"/\n"@id"/g' | \
               grep '"@type": "File"')

while IFS=" " read -r line; do

    id=$(echo "$line" | \
        sed -e 's/^.*"\@id": "//' | \
        sed -e 's/\\"/@#@#@ESCAPED_QUOTE_IN_VALUE_STRING#@#@#/g' | \
        sed -e 's/".*$//' | \
        sed -e 's/@#@#@ESCAPED_QUOTE_IN_VALUE_STRING#@#@#/\\"/g')

    file=$(decode_ro_crate_file_id "$id")
    size=$(echo "$line" | sed -e 's/^.*"contentSize": \([0-9][0-9]*\).*$/\1/')
    hash=$(echo "$line" | sed -e 's/^.*"sha256": "//' | sed -e 's/".*$//')

    if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
        manifest_files["$file"]=1
    else
        manifest_files_string="${manifest_files_string}|$file|"
    fi

    echo -n "."

    if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
        # Register filenames in an array for lookup
        manifest_files["$file"]=1
    else
        # Store filenames in a pipe-delimited string for lookup
        manifest_files_string="${manifest_files_string}|$file|"
    fi

    ((FILES++))

    if [ ! -f "$file" ]; then
        echo
        echo "MISSING: $file"
        ((MISSING++))
        continue
    fi

    # Compare size

    actual_size=$(wc -c < "$file" | awk '{print $1}')

    if [ "$actual_size" != "$size" ]; then
        echo
        echo "INVALID SIZE: $file (Manifest: $size bytes, Actual: $actual_size bytes)"
        ((INVALID++))
        continue # skip checksum comparison
    fi

    # Compare checksum

    calc=$($HASHCMD "$file" | awk '{print $1}')

    if [ "$calc" != "$hash" ]; then
        echo
        echo "INVALID: $file"
        ((INVALID++))
    fi

done <<< "$file_details"

echo
echo "Checking for files not listed in manifest ..."

while IFS= read -r f; do
    rel=${f#./}
    
    # Ignore the RO-Crate metadata and the validation script itself
    if [[ "$rel" == "ro-crate-metadata.json" || \
          "$rel" == "ro-crate-metadata.json.sha256" || \
          "$rel" == "validate.sh" ]]; then
        continue
    fi

    # Now check if this file is in the manifest
    if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
        if [ -z "${manifest_files[$rel]+found}" ]; then
            echo "UNEXPECTED: $rel"
            ((UNEXPECTED++))
        fi
    else
        if [[ "$manifest_files_string" != *"|$rel|"* ]]; then
            echo "UNEXPECTED: $rel"
            ((UNEXPECTED++))
        fi
    fi
done < <(find . -type f | sort)

ERRORS=$((MISSING + INVALID + UNEXPECTED))

echo
echo "Total files validated:  $FILES"
echo "Total invalid files:    $INVALID"
echo "Total missing files:    $MISSING"
echo "Total unexpected files: $UNEXPECTED"
echo
if [ "$ERRORS" -gt 0 ]; then
    echo "Dataset package is NOT valid" >&2
    echo "Errors detected: $ERRORS" >&2
else
    echo "Dataset package is valid"
fi
echo

exit $ERRORS
