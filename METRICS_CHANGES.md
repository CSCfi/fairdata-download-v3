
# Metrics Changes

Dataset download metrics reporting will be simplified in v3 of the service.

## New temporary dataset share access generation events

An event will be reported for the creation of each new temporary dataset share access, which represents each
time a distinct user (or rather browser) is granted access to the dataset, after which they may browse
and download the dataset share content, either fully or partially, as often as they like, until the
temporary dataset share access token expires.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / ACCESS / {ACCESS_ID}

## New authorization events

Each time an authorize request is submitted, whether for a new share access or existing share access, an event will
be reported, including any specified scope.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / AUTHORIZE           / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / AUTHORIZE / {SCOPE} / {ACCESS_ID}

## Explicit API download events

Explicit download events will be reported by the API /download endpoint similarly to v2 but using event
titles which are distinct from v2 event titles:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / COMPLETE           / ( SUCCESS | FAILURE ) / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / PARTIAL  / {SCOPE} / ( SUCCESS | FAILURE ) / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / FILE     / {SCOPE} / ( SUCCESS | FAILURE ) / {ACCESS_ID}

Note: public reports will no longer include such events, but they will be recorded for internal use, to
track the frequency of zip downloads and the ratio of complete, partial, and file downloads.

## New WebDAV events

WebDAV access will be reported for the total number of unique webdav access ids per dataset per day:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / WEBDAV / {ACCESS_ID}

Note: public reports will not include such events, but they will be recorded for internal use, to track
the frequency of WebDAV access.

## New Access Metrics

In order to present meaningful and consistent metrics which reflect overall dataset content access, in a
manner that is compatible with both v2 and v3 of the download service, and which can be used to order
all datasets according to that general access traffic, three new values will be calculated for each
dataset:

    access_days  total days each month when some (any) form of dataset content access occurred
    webdav_days  total days each month when the dataset content was accessed using WebDAV
    api_days     total days each month when the dataset content was accessed via the API

These metrics reflect how active a particular dataset has been with regard to users accessing its content,
and the total day counts are unaffected by the ways in which different users have chosen to access the
dataset content, nor whether accessing/download the complete dataset or only part of the dataset.

## Reporting changes

Reporting will be ordered based on Access Day totals which will be added as a new initial columns to
the existing download metrics table, which will be renamed accordingly, in addition, metrics for Zip
downloads will only report successful downloads:

    Dataset | Access Days | WebDAV Days | API Days | Complete Zip |  Partial Zip | Individual File

The complete set of metrics will be reported in all JSON and CSV files.
