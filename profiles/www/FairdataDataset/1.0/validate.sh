#!/usr/bin/env bash
#----------------------------------------------------------------------------------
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
#----------------------------------------------------------------------------------
#
# Validate the file contents of an RO-Crate using the manifest details contained
# in the ro-crate-metadata.json and ro-crate-metadata.json.sha256 files.
#
# The RO-Crate is expected to be a valid RO-Crate which conforms to the Manifest
# RO-Crate Profile such that every file included in the RO-Crate content is
# specified to be of @type File and to have both a contentSize in bytes and
# sha256 checksum defined. C.f. https://download.fairdata.fi/profiles/Manifest
#
# Reports the following errors if detected:
#
# - MISSING: files listed in the manifest but not found in the RO-Crate content
# - FAIL:    mismatch between manifest details and file on disk
# - EXTRA:   files present in the RO-Crate content but not in the manifest
#
# This script is intended to be highly portable and compatible with most flavors
# of Linux, Windows Subsystem for Linux, and MacOS/Darwin; and should execute
# correctly in most POSIX compatible environments which provide bash version
# 3.2 or later and standard POSIX file utilities.
#
# Execute the script within the root directory of the RO-Crate, e.g.:
#
#     cd <RO-Crate root directory>
#     bash <path_to_script>/validate.sh
#
#----------------------------------------------------------------------------------

OS_TYPE=$(uname)

# Determine Bash version and decide whether to use associative arrays for better performance
USE_ASSOC_ARRAYS=0
if [ "${BASH_VERSINFO:-0}" -ge 4 ]; then
    USE_ASSOC_ARRAYS=1
else
    echo "
*** Warning: Bash version < 4 detected ($BASH_VERSION)
*** This script may fail or run slowly on very large RO-Crates when using
*** older versions of Bash. Consider upgrading to version 4 or higher."
fi

if [ "$QUICK_CHECK" = "true" ]; then
    echo "
*** Warning: Performing quick check using file sizes in place of checksums
*** Full validation is NOT being performed!"
fi

if [ "$TRUST_MANIFEST" = "true" ]; then
    echo "
*** Warning: The validity of ro-crate-metadata.json will NOT be verified against a checksum"
fi

VALIDATION_DIR="$(pwd)"

# Check if RO-Crate is read-only mounted share, and if so, exit with message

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
        echo "Validation does not need to be run on read-only mounted shares"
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

# Extracts tab-separated lines: <@id>\t<contentSize>\t<sha256> for File entities
# regardless of indentation, whitespace, or key ordering in ro-crate-metadata.json.
extract_manifest_files() {
    manifest_path="$1"
    awk '
    BEGIN {
        buf = ""
    }
    {
        line = $0
        gsub(/\r/, "", line)
        buf = (buf == "" ? line : buf " " line)
    }
    END {
        in_str = 0
        esc = 0
        depth = 0
        obj_start = 0
        len = length(buf)

        for (i = 1; i <= len; i++) {
            c = substr(buf, i, 1)

            if (in_str) {
                if (esc) {
                    esc = 0
                } else if (c == "\\") {
                    esc = 1
                } else if (c == "\"") {
                    in_str = 0
                }
                continue
            }

            if (c == "\"") {
                in_str = 1
            } else if (c == "{") {
                depth++
                if (depth == 2) {
                    obj_start = i
                }
            } else if (c == "}") {
                if (depth == 2 && obj_start > 0) {
                    obj = substr(buf, obj_start, i - obj_start + 1)
                    if (is_file_entity(obj)) {
                        id = extract_json_string_field(obj, "@id")
                        size_val = extract_json_scalar_field(obj, "contentSize")
                        sha_val = extract_json_string_field(obj, "sha256")
                        if (id != "") {
                            printf "%s\t%s\t%s\n", id, size_val, sha_val
                        }
                    }
                    obj_start = 0
                }
                depth--
            }
        }
    }

    function is_file_entity(s,    pos, rest, bracket_end, arr) {
        pos = index(s, "\"@type\"")
        while (pos > 0) {
            rest = substr(s, pos + 7)
            gsub(/^[[:space:]]*:[[:space:]]*/, "", rest)
            if (substr(rest, 1, 6) == "\"File\"") {
                return 1
            }
            if (substr(rest, 1, 1) == "[") {
                bracket_end = index(rest, "]")
                if (bracket_end > 0) {
                    arr = substr(rest, 1, bracket_end)
                    if (index(arr, "\"File\"") > 0) {
                        return 1
                    }
                }
            }
            s = rest
            pos = index(s, "\"@type\"")
        }
        return 0
    }

    function extract_json_string_field(s, key,    target, pos, rest, out, j, ch, e) {
        target = "\"" key "\""
        pos = index(s, target)
        while (pos > 0) {
            rest = substr(s, pos + length(target))
            gsub(/^[[:space:]]*:[[:space:]]*/, "", rest)
            if (substr(rest, 1, 1) == "\"") {
                out = ""
                e = 0
                for (j = 2; j <= length(rest); j++) {
                    ch = substr(rest, j, 1)
                    if (e) {
                        out = out "\\" ch
                        e = 0
                    } else if (ch == "\\") {
                        e = 1
                    } else if (ch == "\"") {
                        return out
                    } else {
                        out = out ch
                    }
                }
            }
            s = rest
            pos = index(s, target)
        }
        return ""
    }

    function extract_json_scalar_field(s, key,    target, pos, rest) {
        target = "\"" key "\""
        pos = index(s, target)
        while (pos > 0) {
            rest = substr(s, pos + length(target))
            gsub(/^[[:space:]]*:[[:space:]]*/, "", rest)
            if (substr(rest, 1, 1) == "\"") {
                return extract_json_string_field(s, key)
            }
            match(rest, /^[^,}[[:space:]]]+/)
            if (RSTART > 0) {
                return substr(rest, RSTART, RLENGTH)
            }
            s = rest
            pos = index(s, target)
        }
        return ""
    }
    ' "$manifest_path"
}

# Choose appropriate hashing or size command
if [ "$OS_TYPE" = "Darwin" ]; then
    HASHCMD="shasum -a 256"
    SIZECMD="stat -L -f %z"
else
    HASHCMD="sha256sum"
    SIZECMD="stat -L -c %s"
fi

echo
echo "Package content:  $VALIDATION_DIR"
echo "Package manifest: $MANIFEST_FILE"
echo
if [ "$QUICK_CHECK" = "true" ]; then
    echo "Using $SIZECMD (Quick check mode)"
else
    echo "Using $HASHCMD"
fi

if [ "$TRUST_MANIFEST" != "true" ]; then
    echo "Validating the manifest ..."
    # Validate manifest file
    calc=$($HASHCMD "$MANIFEST_FILE" | awk '{print $1}')
    hash=$(cat "$MANIFEST_FILE.sha256")
    if [ "$calc" != "$hash" ]; then
        echo "The package manifest file is corrupted! Aborting" >&2
        exit 1
    fi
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

while IFS=$'\t' read -r id expected_size hash; do

    file=$(decode_ro_crate_file_id "$id")

    # Ignore special RO-Crate files
    if [[ "$file" == ro-crate-* ]]; then
        continue
    fi

    echo -n "."

    ((FILES++))

    if [ -z "$file" ]; then
        echo
        echo "MISSING: @id value '$id' could not be decoded to path"
        ((MISSING++))
        continue
    fi

    if [ "$USE_ASSOC_ARRAYS" -eq 1 ]; then
        # Register filenames in an array for lookup
        manifest_files["$file"]=1
    else
        # Store filenames in a pipe-delimited string for lookup
        manifest_files_string="${manifest_files_string}|$file|"
    fi

    if [ ! -f "$file" ]; then
        echo
        echo "MISSING: $file"
        ((MISSING++))
        continue
    fi

    # Compare checksum or file size

    if [ "$QUICK_CHECK" = "true" ]; then
        calc=$($SIZECMD "$file")
        expected="$expected_size"
    else
        calc=$($HASHCMD "$file" | awk '{print $1}')
        expected="$hash"
    fi

    if [ "$calc" != "$expected" ]; then
        echo
        echo "INVALID: $file"
        if [ "$QUICK_CHECK" = "true" ]; then
            echo "  Expected size: $expected bytes"
            echo "  Actual size:   $calc bytes"
        else
            echo "  Expected checksum: $expected"
            echo "  Actual checksum:   $calc"
        fi
        ((INVALID++))
    fi

done < <(extract_manifest_files "$MANIFEST_FILE")

echo
echo "Checking for files not listed in manifest ..."

while IFS= read -r f; do
    rel=${f#./}

    # Ignore special RO-Crate files
    if [[ "$rel" == ro-crate-* ]]; then
        continue
    fi

    echo -n "."

    # Now check if this file is in the manifest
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
done < <(find . \( -type f -o -type l \) | while read -r f; do
    if [ -L "$f" ] && [ -d "$f" ]; then
        # Ignore symlinks to directories
        continue
    fi
    printf '%s\n' "$f"
done | sort)

ERRORS=$((MISSING + INVALID + UNEXPECTED))

echo
echo "Total files validated:  $FILES"
echo "Total invalid files:    $INVALID"
echo "Total missing files:    $MISSING"
echo "Total unexpected files: $UNEXPECTED"
echo
if [ "$ERRORS" -gt 0 ]; then
    echo "WARNING: The RO-Crate is INVALID according to the manifest details"
    echo "Errors detected: $ERRORS"
    exit 1
else
    echo "The RO-Crate is VALID according to the manifest details"
    exit 0
fi
echo

