
# Etsin Changes

## FAIR Signposting

Every dataset landing page needs to include FAIR Signposting, which directs agents to the appropriate Metax API
endpoints for retrieving the detached dataset RO-Crate metadata (once Metax is updated to provide RO-Crate metadata).

The inclusion of FAIR Signposting in the head of each preview page accessed via the /preview endpoint
of the Download Service API can be used as a reference for implementation in Etsin, with metadata links directing
to Metax accordingly, once Metax is updated to serve detached dataset RO-Crate metadata.

## Sitemap Manifest

A Sitemap manifest should be generated and provided for general discovery and indexing of dataset landing pages.

The generation and hosting of the sitemap.xml manifest file linking to the preview pages accessible via the /preview endpoint
of the Download Service API can be used as a reference for implementation in Etsin, with links directing to the
Etsin landing pages of the datasets accordingly.

## Configuration changes

Etsin configuration needs to define the root URL of v3 of the Download Service, to use in place of the current
version root URL when users have opted in to the pilot:

```text
DOWNLOAD_SERVICE_V3="https://download-v3.{DOMAIN}"
```

## UI Changes

### User opt-in to download service v3 pilot

A URL parameter `use_download_service_v3` should be supported, which if set to `true`, Etsin will activate use of v3 for all
further requests by creating a cookie `use_download_service_v3` which will be checked for and if present, will result in
Etsin presenting Download Service v3 behavior and options:

```text
https://etsin.fairdata.fi?use_download_service_v3=true

-> create cookie use_download_service_v3
```

### User opt-out from download service v3 pilot

If the URL parameter `use_download_service_v3` is set to `true`, Etsin will deactivate use of v3:

```text
https://etsin.fairdata.fi?use_download_service_v3=false

-> clear cookie use_download_service_v3
```

### If cookie use_download_service_v3 exists

If the user has opted-in to the pilot, Etsin should present a link to the Dataset Download Guide, in the appropriate
language per browser settings (defaulting to English), somewhere clearly in the Data view of each dataset which has
data stored in IDA:

```text
<a href="{DOWNLOAD_SERVICE_V3}/guide/Dataset_Download_Guide_en.html" target="_blank">Dataset Download Guide</a>
<a href="{DOWNLOAD_SERVICE_V3}/guide/Dataset_Download_Guide_fi.html" target="_blank">Fairdata Aineiston Latausopas</a>
<a href="{DOWNLOAD_SERVICE_V3}/guide/Dataset_Download_Guide_sv.html" target="_blank">Fairdata Aineiston Latausopas</a>
```

### When presenting the dataset Data tab

If the user has opted-in to use v3, and v3 of the service is available, all download buttons should be green, since
no generation is required and all zip and file downloads are immediately available via the API (with access credentials);
and if the service isn't available, all should be gray:

```text
if cookie use_download_service_v3:
    if {DOWNLOAD_SERVICE_V3}/api/status == 200 OK and {DOWNLOAD_SERVICE_v3}/api/available/{DATASET_ID} == 200 OK
        All "Download" buttons are green / active
    else
        All "Download" buttons are gray / disabled
else
   do things the old way
```

### When user clicks green / active "Download" button

When a user clicks on a download button, if the user has opted-in to use v3, Etsin should check for the access
credentials cookie, and if present, include the access_id and access_token stored in the cookie when requesting
the guidance content to present to the user in the modal, and should store a fresh cookie with the returned
access_id and access_token in the guidance content response:

```text
if cookie use_download_service_v3:
    parameters = ?dataset_id={DATASET_ID}
    if partial download:
        parameters += &scope=SCOPE # URL encoded folder or file relative pathname
    if cookie {DATASET_ID}_access_id and cookie {DATASET_ID}_access_token:
        parameters += &access_id={cookie {DATASET_ID}_access_id}
        parameters += &access_token={cookie {DATASET_ID}_access_token}
    response = {DOWNLOAD_SERVICE_V3}/api/authorize + parameters
    set cookie {DATASET_ID}_access_id = response['access_id']
    set cookie {DATASET_ID}_access_token = response['access_token']
    Begin immediate download or build and display 'Other download options' modal from response details as provided
else
   do things the old way
```

### Metrics

Rather than presenting total views and total successful downloads, with the new download service, successful
zip package downloads is not the whole picture, and dataset publishers will need to consider all of the access
metrics, including WebDAV access.

It is recommended that the current explicit presentation of total views and successful downloads be replaced
by a "View Metrics" button/link which opens a modal that presents the following dataset-specific metrics to the
user, based on the cached values regularly retrieved from metrics.fairdata.fi, which is the same information as
is presented in the updated monthly reports, and the user is then free to interpret those metrics as they choose:

```text
Total Views:     {total_views}
Details Views:   {details_views}
Data Views:      {data_views}
Events Views:    {events_views}
Maps Views       {maps_views}
Access Granted:  {access_granted}
WebDAV Access:   {webdav_access}
Complete Zip:    {complete_successful}
Partial Zip:     {partial_successful}
Individual File: {file_successful}
```
