
DOWNLOAD_SERVICE_V2="https://download.fairdata.fi:4321"

### User opt-in to download service v2 pilot:

https://etsin.fairdata.fi?use_download_service_v2=true
-> set cookie use_download_service_v2

### User opt-out from download service v2 pilot:
https://etsin.fairdata.fi?use_download_service_v2=false
-> clear cookie use_download_service_v2

### If cookie use_download_service_v2 exists:

Show link <a href="https://download.fairdata.fi:4321/guide" target="_blank">Dataset Download Guide</a> somewhere clearly in Etsin UI

### When generating dataset Data tab:

    if cookie use_download_service_v2:
        if {DOWNLOAD_SERVICE_V2}/api/status == 200 OK
            and {DOWNLOAD_SERVICE_V2}/api/available/{DATASET_ID} == 200 OK
            All "Download" buttons are green / active
        else
            All "Download" buttons are gray / disabled
    else
       do things the old way

### When user clicks green / active "Download" button:

    if cookie use_download_service_v2:
        parameters = ?dataset_id={DATASET_ID}
        if partial download:
            parameters += &scope=SCOPE # folder or file relative pathname
        if cookie {DATASET_ID}_share_id and cookie {DATASET_ID}_share_token:
            parameters += &share_id={cookie {DATASET_ID}_share_id}
            parameters += &share_token={cookie {DATASET_ID}_share_token}
        response = {DOWNLOAD_SERVICE_V2}/api/authorize + parameters
        set cookie {DATASET_ID}_share_id = response['share_id']
        set cookie {DATASET_ID}_share_token = response['share_token']
        Begin immediate download or build and display 'Other download options' modal from response details as provided
    else
       do things the old way
