
# Metax Changes

## Generation of detached dataset RO-Crate metadata

Detached dataset RO-Crate metadata should be provided for all published datasets, regardless of where the
dataset content is stored, as one of the metadata options available for every published dataset,
in addition to Metax DCAT-3 and Datacite.

Datasets with restricted access to file metadata (show_file_metadata = False) must be sanitized of file metadata
if the requesting agent does not have sufficient privileges to see restricted file metadata.

Note that a number of resource descriptions based on reference data require additional details, which are added
when generating the `download/fairdata.py` reference data file and used when generating the RO-Crate metadata
from the Metax dataset metadata.

C.f.

```text
download/metax2rocrate.py
download/fairdata.py
appsupport/build-fairdata-reference-descriptions
appsupport/lib/build_fairdata_reference_descriptions.py
```

## ResourceSync Manifests

ResourceSync manifests, utilized by EOSC for inter-node aggregation, should be generated and provided for automated
discovery of detached dataset RO-Crate metadata for all published datasets, no matter where the dataset content is
stored.
