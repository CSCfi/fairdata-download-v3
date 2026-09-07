
# Etsin Changes

DOWNLOAD_SERVICE_V3="https://download-v3.fairdata.fi"

## User opt-in to download service v3 pilot

https://etsin.fairdata.fi?use_download_service_v3=true
-> set cookie use_download_service_v3

## User opt-out from download service v3 pilot

https://etsin.fairdata.fi?use_download_service_v3=false
-> clear cookie use_download_service_v3

## If cookie use_download_service_v3 exists

Show link <a href="https://download-v3.fairdata.fi/guide" target="_blank">Dataset Download Guide</a> somewhere clearly in Etsin UI

## When generating dataset Data tab

    if cookie use_download_service_v3:
        if {DOWNLOAD_SERVICE_V3}/api/status == 200 OK and {DOWNLOAD_SERVICE_v3}/api/available/{DATASET_ID} == 200 OK
            All "Download" buttons are green / active
        else
            All "Download" buttons are gray / disabled
    else
       do things the old way

## When user clicks green / active "Download" button

    if cookie use_download_service_v3:
        parameters = ?dataset_id={DATASET_ID}
        if partial download:
            parameters += &scope=SCOPE # folder or file relative pathname
        if cookie {DATASET_ID}_access_id and cookie {DATASET_ID}_access_token:
            parameters += &access_id={cookie {DATASET_ID}_access_id}
            parameters += &access_token={cookie {DATASET_ID}_access_token}
        response = {DOWNLOAD_SERVICE_V3}/api/authorize + parameters
        set cookie {DATASET_ID}_access_id = response['access_id']
        set cookie {DATASET_ID}_access_token = response['access_token']
        Begin immediate download or build and display 'Other download options' modal from response details as provided
    else
       do things the old way
