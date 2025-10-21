
Dataset download metrics reporting will be simplified in the v2 of the service.

### New temporary dataset share generation events:

An event will be reported for the creation of each new temporary dataset share, which represents each
time a distinct user (or rather browser) is granted access to the dataset, after which they may browse
and download the dataset share content, either fully or partially, as often as they like, until the
temporary dataset share token expires.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / SHARE / {SHARE_ID}

### Explicit download events:

Explicit download events will be reported by the /download endpoint as per v1:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / COMPLETE / (SUCCESS | FAILURE)
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / PARTIAL / {SCOPE} / (SUCCESS | FAILURE)
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / PARTIAL / {SCOPE} / (SUCCESS | FAILURE)

### WebDAV access events:

WebDAV access will be reported for the total number of unique webdav shares per dataset per day

A custom apache log will be generated (rotated daily) collecting the details for all
WebDAV PROPFIND requests:

    2025-10-16T07:53:40Z "PROPFIND /webdav/j8d851/ Depth: 1" 207
    2025-10-16T07:54:12Z "PROPFIND /webdav/a116b9/baseline/ Depth: 1" 207
    2025-10-16T07:55:03Z "PROPFIND /webdav/42f66e/2025/02/run32/results.csv Depth: 0" 207

As a daily cron job, the WebDAV access log entries for the previous day will be mapped to metrics
events, reported to the metrics service, where the DATASET_ID is derived from the share and the log
TIMESTAMP is normalized to T12:00:00Z on the logged date, distilling log entries into to a single
temporary dataset share event per day:

    {YYYY-MM-DDT12:00:00Z} {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / WEBDAV / {SHARE_ID}

Note: distillation of WebDAV requests to metrics events should be done before the scheduled
generation of each previous day's daily report, so that those events are included.

### Reporting changes:

Reporting for the last month during which metrics exist from both v1 and v2 will be as for v1,
where v2 daily WEBDAV access events will be counted the same as COMPLETE / SUCCESS events (assuming
the user successfully downloaded the entire dataset via WebDAV, as they would be able to).

Reporting for all months following the first full month when only v2 has been in use will only
report per day (and totaled per month, year to date, and total to date) the total number of
temporary dataset shares created for each dataset, the total number of successful download requests
for any share for the complete dataset, folder, or file, and the number of distinct shares accessed
by webdav:

    Dataset | New Shares | Complete Downloads |  Folder Downloads | File Downloads | WebDAV Access

For dataset publishers, the total new shares will be the only truly meaningful metric, indicating
how many unique users (technically browsers) requested and were granted access to the dataset. The
other metrics will be primarily for our use, to track zip download vs WebDAV access of shares. We
may even want to generate two distinct reports, an external report that only includes the new share
counts, and an internal report that also includes the zip vs webdav metrics, for internal use.

Year to date and total to date reporting following the first full month when only v2 has been
in use will only report total temporary dataset shares per dataset, and will equate v1 reported
total successful downloads as the same as v2 total shares, even though not a perfect equivalence
and with values higher than would have been if shares were being used.

A persistent YYYY-MM for the first full month of v2 metrics reporting will be hard-coded
so that if/when reports are regenerated, reports for months before that recorded milestone will
use the old format, and those after will use the new format. 

After only reporting total temporary dataset shares, the other metrics for explicit download and
WebDAV access will continue to be aggregated, for internal use, but not included in any publically
accessible reports.
