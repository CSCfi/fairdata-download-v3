#!/usr/bin/env bash
# ------------------------------------------------------------------------------
# validate — Validate the dataset using manifest.txt
#
# Reports only problems:
#   - MISSING: files listed in manifest but not found
#   - FAIL:    size or checksum mismatch
#   - EXTRA:   files present but not listed in manifest
#
# Compatible with Linux and MacOS/Darwin
# ------------------------------------------------------------------------------

OS_TYPE=$(uname)

# Determine Bash version and decide whether to use associative arrays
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

MANIFEST_FILE="$VALIDATION_DIR/manifest.txt"

if [ ! -f "$MANIFEST_FILE" ]; then
    echo "Error: The file $MANIFEST_FILE does not exist" >&2
    exit 1
fi

cd "$VALIDATION_DIR" || {
    echo "Error: Unable to change to directory $VALIDATION_DIR" >&2
    exit 1
}

# Choose appropriate hashing tool

if [ "$OS_TYPE" = "Darwin" ]; then
    HASHCMD="shasum -a 256"
else
    HASHCMD="sha256sum"
fi

# Initialize counters
FILES=0
VALIDATED=0
MISSING=0
INVALID=0
EXTRA=0
UNEXPECTED=0
ERRORS=0

echo
echo "Package content:  $VALIDATION_DIR"
echo "Package manifest: $MANIFEST_FILE"
echo
echo "Validating all files listed in manifest ..."
echo "Using $HASHCMD"

# Initialize manifest tracking
if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
    declare -A manifest_files
else
    manifest_files_string=""
fi

while IFS= read -r line; do

    echo -n "."

    # Format: "<size><space><hash><space><pathname>"
    size=$(echo "$line" | awk '{print $1}')
    hash=$(echo "$line" | awk '{print $2}')
    file=$(echo "$line" | awk '{$1=$2=""; sub(/^  /,""); print}')

    if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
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

done < "$MANIFEST_FILE"

echo
echo "Checking for files not listed in manifest ..."

while IFS= read -r f; do
    rel=${f#./}
    if [[ $rel == data/* ]]; then
        if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
            if [ -z "${manifest_files[$rel]+found}" ]; then
                echo
                echo "UNEXPECTED: $rel"
                ((UNEXPECTED++))
            fi
        else
            if [[ "$manifest_files_string" != *"|$rel|"* ]]; then
                echo
                echo "UNEXPECTED: $rel"
                ((UNEXPECTED++))
            fi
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
