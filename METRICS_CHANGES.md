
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

## Explicit download events

Explicit download events will be reported by the API /download endpoint similarly to v2 but using event
titles which are distinct from v2 event titles:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / COMPLETE           / ( SUCCESS | FAILURE ) / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / PARTIAL  / {SCOPE} / ( SUCCESS | FAILURE ) / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / FILE     / {SCOPE} / ( SUCCESS | FAILURE ) / {ACCESS_ID}

Note: public reports will no longer include such events, but they will be recorded for internal use, to
track the frequency of zip downloads and the ratio of complete, partial, and file downloads.

## WebDAV access events

WebDAV access will be reported for the total number of unique webdav access ids per dataset per day:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / WEBDAV / {ACCESS_ID}

Note: public reports will not include such events, but they will be recorded for internal use, to track
the frequency of WebDAV access.

## Interpretaton and Mapping of Legacy Metrics

Legacy download events will be analyzed, and ACCESS creation events per v3 will be created, though
the correlation will be imperfect.

It is anticipated that all legacy DOWNLOAD events based on each unique authorized download token will
be counted as a single ACCESS event; though it needs to be determined whether that will overly skew
the year-to-date and to-date totals to an unreasonable degree.

## Reporting changes

Reporting will be based exclusively on ACCESS creation events which will be added as a new initial column to
the existing views table, which will be renamed accordingly:

    Dataset | Total Views | Details Views | Data Views | Events Views | Maps Views | Access Granted

For dataset publishers, the total occurrences of access granted will be the only truly meaningful metric
regarding consumption, indicating how many unique users (technically browsers) requested and were granted
access to the dataset.

The other metrics will be primarily for our use, to track zip download vs WebDAV access of dataset shares. An internal
report may later be generated which details more specific events such as the following:

    Dataset | Complete Downloads |  Folder Downloads | File Downloads | WebDAV Access
