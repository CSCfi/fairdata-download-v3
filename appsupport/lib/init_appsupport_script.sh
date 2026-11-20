#!/usr/bin/env bash
#--------------------------------------------------------------------------------
# Provides configuration initialization to scripts located one directory level
# down from the repository root.
#--------------------------------------------------------------------------------

ID=$(id -u -n)

if [ "$RUN_AS_ROOT" = "true" ]; then
    if [ "$ID" != "root" ]; then
        sudo -E "$0" "$@"
        exit $?
    fi
else
    if [ "$ID" != "download" ]; then
        sudo -E -u download "$0" "$@"
        exit $?
    fi
fi

umask 007

# /CLONED_REPOSITORY_ROOT/lib/init_script.sh
INIT_SCRIPT_PATHNAME=$(realpath "${BASH_SOURCE[0]}")
INIT_SCRIPT_DIR=$(dirname "$INIT_SCRIPT_PATHNAME")
INIT_SCRIPT=$(basename "$INIT_SCRIPT_PATHNAME")
APPSUPPORT_ROOT=$(dirname "$INIT_SCRIPT_DIR")
ROOT=$(dirname "$APPSUPPORT_ROOT")

if [ -z "$SCRIPT" ]; then
    SCRIPT_PATHNAME=$(realpath "$0")
    SCRIPT_DIR=$(dirname "$SCRIPT_PATHNAME")
    SCRIPT=$(basename "$SCRIPT_PATHNAME")
fi

if [ -z "$USAGE" ]; then
    USAGE="
Usage: $SCRIPT [-h]

-h  display this message
"
fi

if [ "$1" = "-h" ]; then
    echo "$USAGE"
    exit 0
fi

#--------------------------------------------------------------------------------

if [ -z "$DOWNLOAD_SETTINGS" ]; then
    if [ -f "$ROOT/settings.cfg" ]; then
        DOWNLOAD_SETTINGS="$ROOT/settings.cfg"
    elif [ -f "$ROOT/config" ]; then
        DOWNLOAD_SETTINGS="$ROOT/config/settings.cfg"
    fi
fi

if [ ! -f "$DOWNLOAD_SETTINGS" ]; then
    echo "Could not find configuration file $DOWNLOAD_SETTINGS" >&2
    exit 1
fi

ENV_DEBUG="$DEBUG"
ENV_TEST_DATASET_ID="$TEST_DATASET_ID"

source "$DOWNLOAD_SETTINGS"

#--------------------------------------------------------------------------------

if [ "$ENV_DEBUG" ]; then
    DEBUG="$ENV_DEBUG"
fi

if [ "$ENV_TEST_DATASET_ID" ]; then
    TEST_DATASET_ID="$ENV_TEST_DATASET_ID"
fi

#--------------------------------------------------------------------------------

LANG="C.UTF-8"
LC_ALL="C.UTF-8"
PYTHONIOENCODING="utf-8"
PYTHONUTF8=1
PYTHONUNBUFFERED=1

#--------------------------------------------------------------------------------

verify_required_value() {

    local VARNAME="$1"

    if [[ -z "$VARNAME" ]]; then
        echo "Missing name parameter" >&2
        exit 1
    fi

    local VALUE="${!VARNAME}"

    if [[ -z "$VALUE" ]]; then
        echo "Error: $VARNAME is missing or empty" >&2
        exit 1
    fi
}

verify_directory_exists() {
    local DIRECTORY="$1"
    if ! timeout -k 1s 3s test -d "$DIRECTORY" 2>/dev/null; then
        echo "Error: The specified directory $DIRECTORY does not exist or the check timed out" >&2
        exit 1
    fi
}

run_python() {
    if [[ "$ENVIRONMENT" == "DEV" || "$ENVIRONMENT" == "TEST" || "$ENVIRONMENT" == "STAGING" ]]; then
        # In DEV/TEST/STAGING, we run coverage and we DON'T use exec so the rest of the script can finish
        python -m coverage run --rcfile="$ROOT/.coveragerc" --parallel-mode "$@"
    else
        # In all other environments, use exec and unbuffered output to optimize signal handling and process management
        exec python -u "$@"
    fi
}

#--------------------------------------------------------------------------------

verify_required_value "ENVIRONMENT"
verify_required_value "TRUSTED_SERVICE_TOKEN"
verify_required_value "DOWNLOAD_HOST"
verify_required_value "DOWNLOAD_SETTINGS"
verify_required_value "DOWNLOAD_CACHE_DIR"
verify_required_value "IDA_DATA_ROOT"
verify_required_value "METAX_URL"

#--------------------------------------------------------------------------------

CURL_OPS="--fail -k -s -S"
CURL_GET="curl $CURL_OPS"
CURL_POST="curl $CURL_OPS -X POST"
CURL_DELETE="curl $CURL_OPS -X DELETE"
CURL_MKCOL="curl $CURL_OPS -X MKCOL"
CURL_PATCH="curl $CURL_OPS -X PATCH"

FLASK_APP="download"
METAX_URL=$(echo "$METAX_URL" | sed -e 's/\/$//')
if [ "$METAX_PASS" ]; then
    METAX_AUTH_HEADER="Authorization: Token ${METAX_PASS}"
fi

#--------------------------------------------------------------------------------

OUT="/var/tmp/download_service_appsupport_${SCRIPT}_$$.out"
ERR="/var/tmp/download_service_appsupport_${SCRIPT}_$$.err"

cleanup() {
    rm -f $OUT 2>/dev/null
    rm -f $ERR 2>/dev/null
}

trap cleanup EXIT

#--------------------------------------------------------------------------------

if [ -z "$DOWNLOAD_VENV" ]; then
    DOWNLOAD_VENV="$ROOT/venv"
fi

verify_directory_exists "$DOWNLOAD_VENV"
verify_directory_exists "$DOWNLOAD_CACHE_DIR/dataset-shares"
verify_directory_exists "$IDA_DATA_ROOT/control"

if [ -e "$IDA_DATA_ROOT/control/OFFLINE" ]; then
    echo "Error: The IDA service is offline! Aborting" >&2
    exit 1
fi

if [ "$DEBUG" = "true" ]; then
    echo "ENVIRONMENT:           $ENVIRONMENT" >&2
    echo "FLASK_APP:             $FLASK_APP" >&2
    echo "ROOT:                  $ROOT" >&2
    echo "INIT_SCRIPT_PATHNAME:  $INIT_SCRIPT_PATHNAME" >&2
    echo "INIT_SCRIPT_DIR:       $INIT_SCRIPT_DIR" >&2
    echo "INIT_SCRIPT:           $INIT_SCRIPT" >&2
    echo "SCRIPT_PATHNAME:       $SCRIPT_PATHNAME" >&2
    echo "SCRIPT_DIR:            $SCRIPT_DIR" >&2
    echo "SCRIPT:                $SCRIPT" >&2
    echo "DOWNLOAD_HOST:         $DOWNLOAD_HOST" >&2
    echo "DOWNLOAD_SETTINGS:     $DOWNLOAD_SETTINGS" >&2
    echo "DOWNLOAD_CACHE_DIR:    $DOWNLOAD_CACHE_DIR" >&2
    echo "DOWNLOAD_VENV:         $DOWNLOAD_VENV" >&2
    echo "IDA_DATA_ROOT:         $IDA_DATA_ROOT" >&2
    echo "METAX_URL:             $METAX_URL" >&2
    echo "TOKEN_LIFESPAN:        $DATASET_SHARE_TOKEN_LIFESPAN" >&2
    echo "TOKEN_MAX_LIFESPAN:    $DATASET_SHARE_TOKEN_MAX_LIFESPAN" >&2
    echo "SIMULATE_FILE_LINKS:   $SIMULATE_DATASET_SHARE_FILE_LINKS" >&2
    echo "SIMULATE_PRODUCTION:   $SIMULATE_PRODUCTION" >&2
    echo "TEST_DATASET_ID:       $TEST_DATASET_ID" >&2
fi

#--------------------------------------------------------------------------------

if [ "$TEST_DATASET_ID" ]; then
    TEST_DATASET="${ROOT}/tests/datasets/${TEST_DATASET_ID}"
    TEST_DATASET_JSON="${TEST_DATASET}/fairdata_metax_dataset.json"
    TEST_DATASET_FILES_JSON="${TEST_DATASET}/fairdata_metax_files.json"
    TEST_DATASET_DATACITE="${TEST_DATASET}/datacite.xml"
    TEST_DATASET_FROZEN_AREA_ROOT="${TEST_DATASET}/frozen_area_root"
fi

#--------------------------------------------------------------------------------

export APPSUPPORT_ROOT
export FLASK_APP
export ROOT
export HTTPD_USER
export DOWNLOAD_HOST
export DOWNLOAD_SETTINGS
export DOWNLOAD_CACHE_DIR
export DOWNLOAD_VENV
export TRUSTED_SERVICE_TOKEN
export METAX_URL
export METAX_PASS
export METAX_AUTH_HEADER
export FDWE_API
export FDWE_TOKEN
export IDA_DATA_ROOT
export IDA_TEST_PROJECT
export DATASET_SHARE_ACCESS_TOKEN_SECRET
export DATASET_SHARE_ACCESS_TOKEN_LIFESPAN
export DATASET_SHARE_ACCESS_TOKEN_MAX_LIFESPAN
export SIMULATE_DATASET_SHARE_FILE_LINKS
export SIMULATE_PRODUCTION
export TEST_DATASET_ID
export TEST_DATASET
export TEST_DATASET_JSON
export TEST_DATASET_FILES_JSON
export TEST_DATASET_DATACITE
export TEST_DATASET_FROZEN_AREA_ROOT
export TESTING
export LANG
export LC_ALL
export PYTHON
export PYTHONIOENCODING
export PYTHONUTF8
export PYTHONUNBUFFERED
