
Dataset download metrics reporting will be simplified in v2 of the service.

### New temporary dataset share access generation events:

An event will be reported for the creation of each new temporary dataset share access, which represents each
time a distinct user (or rather browser) is granted access to the dataset, after which they may browse
and download the dataset share content, either fully or partially, as often as they like, until the
temporary dataset share access token expires.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / ACCESS / {ACCESS_ID}

### New authorization events

Each time an authorize request is submitted, whether for a new share access or existing share access, an event will
be reported, including any specified scope.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / AUTHORIZE / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / AUTHORIZE / {ACCESS_ID} / {SCOPE}

### Explicit download events:

Explicit download events will be reported by the /download endpoint similarly to v1 except that we
will only track download requests, not whether they succeeded or failed, as we have no control over
what happens on the client side or why a download failed -- any service errors causing download
failure will be logged separately. What we primarily care about now is the distribution of downloads
to WebDAV mounts, indicating how users are preferring to obtain dataset content:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / COMPLETE
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / PARTIAL / {SCOPE}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / FILE / {SCOPE}

Note: public reports will no longer include such events, but they will be recorded for internal use, to
track the frequency of zip downloads and the ratio of complete, partial, and file downloads

### WebDAV access events:

WebDAV access will be reported for the total number of unique webdav access ids per dataset per day

A custom apache log will be generated (rotated daily) collecting the details for all
WebDAV PROPFIND requests:

    {YYYY-MM-DDThh:mm:ssZ} "PROPFIND /webdav/ACCESS_ID/... Depth: ..." 207

E.g.

    2025-10-16T07:53:40Z "PROPFIND /webdav/j8d851/ Depth: 1" 207
    2025-10-16T07:54:12Z "PROPFIND /webdav/a116b9/baseline/ Depth: 1" 207
    2025-10-16T07:55:03Z "PROPFIND /webdav/42f66e/2025/02/run32/results.csv Depth: 0" 207

As a daily cron job, the WebDAV access log entries for the previous day will be mapped to metrics
events, reported to the metrics service, where the DATASET_ID is derived from the access events and the log
TIMESTAMP is normalized to T12:00:00Z on the logged date, distilling log entries into to a single
temporary dataset share access event per day:

    {YYYY-MM-DDT12:00:00Z} {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / WEBDAV / {ACCESS_ID}

Note: distillation of WebDAV requests to metrics events should be done before the scheduled
generation of each previous day's daily report, so that those events are included.

Note: public reports will not include such events, but they will be recorded for internal use, to track
the frequency of WebDAV access

### Interpretaton and Mapping of Legacy Metrics:

Legacy v1 download events will be analyzed, and ACCESS creation events per v2 will be created, though
the correlation will be imperfect.

All legacy DOWNLOAD events for a given user on a given date will be counted as a single ACCESS event
for that user, with a dynamically generated simulated share access id starting with 'xxx' generated and the
datetime for the event normalized to noon on that date

### Reporting changes:

Reporting will be based exclusively on ACCESS creation events which will be added as a new initial column to
the existing views table, which will be renamed accordingly:

Dataset | Access Granted | Total Views | Details Views | Data Views | Events Views | Maps Views

For dataset publishers, the total occurrences of access granted will be the only truly meaningful metric
regarding consumption, indicating how many unique users (technically browsers) requested and were granted
access to the dataset.

The other metrics will be primarily for our use, to track zip download vs WebDAV access of dataset shares. An internal
report may later be generated which details the following:

    Dataset | New Access | Complete Downloads |  Folder Downloads | File Downloads | WebDAV Access
