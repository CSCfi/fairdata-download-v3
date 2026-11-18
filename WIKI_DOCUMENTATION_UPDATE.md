<!-- markdownlint-disable MD041 -->

The following is an updated version of the page content of the `fairdata.fi` user documentation page [https://www.fairdata.fi/en/dataset-views-and-downloads/](https://www.fairdata.fi/en/dataset-views-and-downloads/) which explains the new Fairdata dataset metrics reports per the new additions for tracking total access days per month, year to date, and to date. The markdown content below the triple horizontal rules immediately below should be copy-pastable directly into the wiki page editor, entirely replacing the existing page content.

----
----
----

# Dataset Metrics

## Dataset view and access metrics in Etsin

Each dataset landing page in Etsin includes a summary of key metrics for the dataset, including the total number of page views and, for datasets stored in the IDA Service, metrics pertaining to user access of the dataset content since the dataset was published.

Metrics pertaining to access of dataset content are also gathered and reported for datasets which are stored in the IDA Service.

Dataset metrics are updated once per day, and become visible on a dataset's landing page within a day following when the first view and/or access event is recorded.

Dataset metrics have been recorded since 2021-08.

**Note:** The dataset metrics reported for the Fairdata services are primarily intended for internal service management and do not provide any indication of actual dataset utilization in research. Only citations can reliably provide such insights, and dataset publishers should track citations of their published datasets and not infer too much from the metrics reported for the Fairdata services. The Fairdata services do not track nor report citations of published datasets.

### What do the different reported metrics mean?

#### Total Views

The total number of page views of all of the four dataset view tabs, per unique visitor per day, since the dataset was published.

#### Details Views

The total number of page views of the dataset Details tab, per unique visitor per day, since the dataset was published.

#### Data Views

The total number of page views of the dataset Data tab, per unique visitor per day, since the dataset was published.

#### Events Views

The total number of page views of the dataset Events tab, per unique visitor per day, since the dataset was published.

#### Maps Views

The total number of page views of the dataset Maps tab, per unique visitor per day, since the dataset was published.

#### Total Days Accessed

The total number of days when at least one user accessed the dataset content in any manner, either downloading the dataset wholly or in part, or mounting the dataset content remotely.

Given the broad range of variability in dataset type, content organization, byte size, and file counts, as well as the various ways in which users who are granted access to a dataset's content can interact with and consume that dataset content, the most reliably informative and meaningful metric to gauge user engagement with a given dataset, insofar as the Fairdata Download Service is able to track, is the total number of days per month, year to date, and total to date during which at least one user accessed the dataset content in some manner; which is what is reported in Etsin and in the online dataset metrics reports (detailed below).

Other dataset metrics are collected and available in both the HTML reports as well as in JSON and CSV format via the online dataset report pages, but they are intended primarily for Fairdata internal use and require specialized knowledge of how the Fairdata services function, and may be easily misinterpreted by end users; therefore, they are not included in any user-targeted online content.

#### WebDAV Days Accessed

The total number of days when at least one user accessed the dataset content via WebDAV, either downloading the dataset wholly or in part, or mounting the dataset content remotely.

#### API Days Accessed

The total number of days when at least one user accessed the dataset content via the API, either downloading the dataset wholly or in part as a zip archive, or downloading individual dataset files.

#### Access Granted

The total number of times a user requested and was granted access to the dataset content.

**Note:** Previous versions of the Fairdata Download Service granted single use access for each individual download request; however, latter versions of the service grant time-limited access such that all mount and download requests using the time-limited access credentials are not counted indivudially as distinct access granted events. This results in some degree of skewing of the totals for datasets which have been published and accessed via both older and newer versions of the service, and such skewing should be taken into account when interpreting this metric.

#### WebDAV Access

A coarse, imprecise metric that corresponds to the total number of WebDAV pseudo-sessions for each particular access granted, which provides a rough indication of access via WebDAV.

**Note:** Due to the technical nature of WebDAV access, it is not practical to track the precise nature of user access via WebDAV with regards to complete or partial download of the dataset content. This metric is intended only for internal use and is not expected to offer significant value to dataset publishers.

#### Complete Zip Downloads

The total number of successful complete downloads of the dataset via the API as a zip archive.

**Note:** This metric does not include any successful complete downloads via WebDAV and should not be presumed to reflect the total number of successful complete downloads of the dataset content.

#### Partial Zip Downloads

The total number of successful partial downloads of the dataset via the API as a zip archive.

**Note:** This metric does not include any successful partial downloads via WebDAV and should not be presumed to reflect the total number of successful partial downloads of the dataset content.

#### Individual File Downloads

The total number of successful individual dataset file downloads via the API.

**Note:** This metric does not include any successful downloads via WebDAV and should not be presumed to reflect the total number of successful individual dataset file downloads.

## Online Metrics Reports

The latest complete dataset reports are available at [https://metrics.fairdata.fi/reports/DATASETS-this-month.html](https://metrics.fairdata.fi/reports/DATASETS-this-month.html).

In addition to totals to date, as provided in Etsin, reports are also provided for each year to date and per month, since 2021-08.

## Frequently Asked Questions

### What do you track?

We track and report metrics pertaining to published datasets in Fairdata Etsin:

* Views of (visits to) a dataset landing page or any of its sub-view pages
* Days during which any user has accessed the dataset content in any manner
* Access to dataset content granted to unique users
* WebDAV requests pertaining to dataset content
* API requests for complete dataset download as a zip file
* API requests for partial (folder) dataset download as a zip file
* API requests for individual dataset file download

For each type of event for which metrics are tracked and analyzed, we record (where relevant to the event):

* **Visitor:** A fully anonymized visitor identifier
* **Dataset ID:** The unique internal identifier of the dataset
* **Access ID:** The unique identifier of the per-user access granted to the dataset content
* **Event scope:** A normalized, path structured title defining the particular scope and nature of the event
* **Content:** For explicit API download events, whether the download includes the complete dataset, partial dataset, or an individual dataset file
* **Success:** For explicit API download events, whether the download was successful or not
* **User environment:** For view events, key characteristics of the user environment, including operating system, browser, language, and display resolution

### What is an event?

An explicit request by a unique user (human or machine) for dataset related information from a Fairdata service, either a web view or access to the dataset content via Fairdata Etsin or the Fairdata Download Service.

### What is a view?

The presentation of a dataset specific web page in Fairdata Etsin, either the primary landing page for the dataset, or a secondary presentation providing more detailed or specialized information pertaining to the dataset (tabs).

### How do you track?

Events are reported and recorded as they occur, from which monthly reports are regularly generated. View and access totals for each month are calculated for month to date, year to date, and totals to date since recording of dataset events began (2021-08).

### Where can I find the reports?

Each dataset will show its own metrics in the Etsin's dataset landing page. Additionally, the latest dataset reports are available at [https://metrics.fairdata.fi/reports/DATASETS-this-month.html](https://metrics.fairdata.fi/reports/DATASETS-this-month.html) which provides the dataset reports for the current month, year to date, and total to date. To view reports for another month, click on “SELECT PERIOD” in the upper right corner and select the desired month from the listing on the left, then select “DATASETS” from the top level navigation menu to view the dataset reports for that month.

### How can I see metrics for a particular dataset?

The latest key metrics for an individual dataset can be seen on the dataset landing page in Etsin. The page will show total views of a dataset and total access days during which the dataset content was accessed in some manner.

You can also search by dataset identifier in the report tables to limit the report view to matching table entries, as well as download the provided JSON and CSV reports and reference the relevant rows for the datasets of interest. Note! The dataset identifier here is Etsin's internal identifier (not URN/DOI) visible in the url of the dataset's landing page.

### How often are the reports updated?

Reports for the current month are updated once per hour, to continually reflect newly aggregated data.

### How do you deal with robots?

Requests made by robots (aka crawlers, spiders, bots) are blocked by the service and therefore do not result in recorded events.

### What is the difference between a machine and a robot?

A machine request is an automated request initiated by a human user, e.g. a script accessing data and running an analysis on the data. A robot request is an automated request made by e.g. a search engine crawler.

### How can I see the most viewed datasets?

In view report tables in [https://metrics.fairdata.fi/reports](https://metrics.fairdata.fi/reports), datasets are ordered from most viewed to date to least viewed to date.

### How can I see the most accessed datasets?

In access report tables in [https://metrics.fairdata.fi/reports](https://metrics.fairdata.fi/reports), datasets are ordered from most access days to date to least access days to date.

### How can I see dataset metrics for a particular month?

The latest dataset reports, containing all datasets, are available at [https://metrics.fairdata.fi/reports/DATASETS-this-month.html](https://metrics.fairdata.fi/reports/DATASETS-this-month.html) which provides the dataset reports for the current month, year to date, and total to date. To view reports for another month, click on “SELECT PERIOD” in the upper right corner and select the desired month from the listing on the left, then select “DATASETS” from the top level navigation menu to view the dataset reports for that month.

If the selected month is prior to the current month, then the month to date totals will be complete for that month; however, the year to date and total to date values shown will be up to only that particular month.

### How can I see dataset metrics for a particular year?

From any report view, click on “SELECT PERIOD” in the upper right corner of the report view, select the latest month for for the desired year from the listing of available months on the left, and from the initial report presented, click on “DATASETS” in the top navigation menu. If the selected month is December (12) of a year prior to the current year, then the year to date totals will be complete for that year, else they will simply be the partial totals to date for the selected month and year.

### How can I obtain metrics in a format suitable for automated processing?

Below each report table, there are links to both JSON and CSV encoded representations corresponding to the data included in the table, and in some cases, additional data not included in the table. Note that data included in the JSON and CSV encoded reports are intended for internal Fairdata use and requires specialized knowledge of the behavior of the Fairdata services to properly interpret.

In addition, the total values to date for all datasets are available in JSON format from [https://metrics.fairdata.fi/reports/datasets.json](https://metrics.fairdata.fi/reports/datasets.json)

### How do you anonymize users?

For each view event, we record an anonymized visitor identifier. This anonymized visitor identifier changes for a user every 24 hours, hence a user viewing the same record on two different days will have two different anonymized visitor identifiers.

The anonymized visitor identifier is generated using a “fingerprint” of user identifying information such as IP address, browser agent, etc. combined with a randomly generated text value (a salt) and encrypted using a one-way cryptographic hash function. The salt (random text value) is irretrievably discarded and regenerated every 24 hours. None of the information constituting the “fingerprint” used to generate the anonymous user identifier is stored persistently.

Discarding the randomly generated salt every 24 hours, such that it can never be retrieved, ensures that the anonymized visitor identifiers are fully anonymized, not merely pseudonomized.

### Can I opt-out of the usage statistics tracking?

No, it is not possible to opt-out. The usage statistics tracking is cookieless and fully anonymized and is done on the server-side.

### Who do you share usage statistics with?

Generated reports based on aggregated event data are publically available without restriction, and do not include any sensitive data nor any personal Identifiable Information (PII).

### What do you share with third parties?

We share only the publically available data included in generated reports, which is available to anyone. No special data is ever shared with any third parties. We never share the raw event data, even though such data is fully anonymized.

### Do you support usage statistics for a community?

No.

### Do you track my search queries?

No.

### Do you do any manual or automatic profiling of users?

No.

### Do you track citations of published datasets?

No.
