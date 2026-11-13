
# Metrics Changes

Dataset download metrics reporting will be simplified in v3 of the service.

## New temporary dataset share access generation events

An event will be reported for the creation of each new temporary dataset share access, which represents each time a distinct user (or rather browser) is granted access to the dataset, after which they may browse and download the dataset share content, either fully or partially, as often as they like, until the temporary dataset share access token expires.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / ACCESS / {ACCESS_ID}

## New authorization events

Each time an authorize request is submitted, whether for a new share access or existing share access, an event will be reported, including any specified scope.

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / AUTHORIZE           / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / AUTHORIZE / {SCOPE} / {ACCESS_ID}

## Explicit API download events

Explicit download events will be reported by the API /download endpoint similarly to v2 but using event titles which are distinct from v2 event titles:

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / COMPLETE           / ( SUCCESS | FAILURE ) / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / PARTIAL  / {SCOPE} / ( SUCCESS | FAILURE ) / {ACCESS_ID}
    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / API / FILE     / {SCOPE} / ( SUCCESS | FAILURE ) / {ACCESS_ID}

Note: public reports will no longer include such events, but they will be recorded for internal use, to track the frequency of zip downloads and the ratio of complete, partial, and file downloads.

## New WebDAV events

WebDAV access will be reported for the total number of (approximated) webdav access sessions per access ID derived from PROPFIND requests (providing very coarse indication of general WebDAV access, though precise WebDAV interaction cannot be tracked):

    {ENVIRONMENT} / DOWNLOAD / {DATASET_ID} / WEBDAV / {ACCESS_ID}

## New Access Metrics

In order to present meaningful and consistent metrics which reflect overall dataset content access, in a manner that is compatible with both v2 and v3 of the download service, and which can be used to order all datasets according to that general access traffic, three new values will be calculated for each dataset, based on recorded events:

    access_days  total days each month when some (any) form of dataset content access occurred
    webdav_days  total days each month when the dataset content was accessed using WebDAV
    api_days     total days each month when the dataset content was accessed via the API

These metrics reflect how active a particular dataset has been with regard to users accessing its content, and the total day counts are unaffected by the ways in which different users have chosen to access the dataset content, nor whether accessing/download the complete dataset or only part of the dataset.

## Reporting changes

Dataset HTML reports will be simplified to report the new access day metrics and WebDAV access, along with successful zip and file downloads, but omitting metrics about total requests and failed downloads:

    Dataset
    Total Days Accessed
    WebDAV Days Accessed
    API Days Accessed
    Access Granted
    WebDAV Access
    Complete Zip Downloads
    Partial Zip Downloads
    Individual File Downloads

All Download Service events that have been recorded and reported to date will continue to be recorded and reported, just not in the HTML reports, but will be available in the JSON and CSV reports, and those metrics will also be available to Etsin in the syndicated JSON summary `datasets.json` of all dataset metrics to date.

### Etsin UI changes

In conjunction with deploying the updated reporting and re-generating all legacy reports to date, Etsin should be updated so that in the "Metrics" section of each dataset landing page, "Downloads (total)" should no longer be presented as a key metric, as it no longer can be presumed to reflect total downloads as it does not include any WebDAV access.

The best option is likely to not show any explicit metrics in the page content, but rather, in the "Metrics" section provide a button that will open a modal that shows in a two column table the same information that is shown for the dataset in the HTML report page, combining both the view and download table total to date metrics, obtained from `datasets.json` for that dataset::

    ---------------------------------------------
    |  Total Views                    |   123   |
    |  Details Views                  |   123   |
    |  Data Views                     |   123   |
    |  Events Views                   |   123   |
    |  Maps Views                     |   123   |
    |  Total Days Accessed            |   123   |
    |  WebDAV Days Accessed           |   123   |
    |  API Days Accessed              |   123   |
    |  Access Granted                 |   123   |
    |  WebDAV Access                  |   123   |
    |  Complete Zip Downloads         |   123   |
    |  Partial Zip Downloads          |   123   |
    |  Individual File Downloads      |   123   |
    ---------------------------------------------

Users then are presented with exactly the same information that is presented in the HTML reports, in exactly the same order, and are free to intepret those values as they like.

There also should be a link, either next to the button or in the modal with a link to the Fairdata documentation page [Dataset Views and Downloads](https://www.fairdata.fi/en/dataset-views-and-downloads/).

### Rationale and comments

* All Download Service events that have been recorded and reported to date will continue to be recorded and reported (just not in the HTML reports, but only in the JSON and CSV reports)

* With the adoption of WebDAV mounts and rclone copy, there will be fewer zip downloads for many datasets, and few to zero zip downloads for larger datasets, so total zip downloads as a metric will no longer reliably reflect how often/much a given dataset has been accessed by users and cannot be used to reliably order datasets in any meaningful way (and never reliably indicated actual utilization of the dataset in research, so it's actually good to not enable users to delude themselves with such metrics)

* For technical reasons due to the nature of how WebDAV/HTTP works, we cannot effectively and reasonably track the exact nature of WebDAV access, only a coarse pseudo-session frequency providing a very general indication of WebDAV utilization, and therefore we cannot track whether users who are accessing the dataset content via WebDAV fully download the dataset, partially download the dataset, only download a file, or mount the dataset and interact with it live — thus WebDAV events cannot be mapped in any way to complete/partial download events

* The single most reliable and meaningful metric we can provide to dataset publishers to indicate general level of user engagement with dataset content, and which will be properly interpreted by users, is total access days, which works for all datasets for all time and is resistant to distortion due to the variabilities of dataset characteristics and user access choices and behavior (whether any users will either understand that metric or be satisfied with that metric is unknown, but we should still offer it, because it is the single most accurate and consistent metric we can offer)

* We have no obligation to provide any metrics of any kind to dataset publishers, and have simply allowed our own internal metrics reports to be available to dataset publishers, in the case they are found useful, and we are free to change those metrics however we choose, to suit our own purposes

* Dataset publishers should not be using ANY metrics we provide to determine how much their dataset is being utilized in actual research — the only reliable and true metric for actual utilization of datasets are citations, which we do not provide, and for which there are many well established services and processes for tracking, and we should encourage dataset publishers to look to citations and not our metrics to determine how much their dataset is being used in actual research

Note that the use of RO-Crate by the new Download Service has no direct relation to metrics or reporting. We are using RO-Crate as a means to structure and describe the new dataset packages. Whether users download those dataset packages as monolithic zip files, or use rclone copy, or mount the dataset share and copy it with native OS tools, the end result is the same, and would be the same even if we didn't use RO-Crate.
