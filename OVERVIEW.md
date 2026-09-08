
# Overview

This document provides an overview of the motivations for and the key features of v3
the Fairdata Download Service v3.

## Key Deficiencies of v2 of the Fairdata Download Service

* Zip packages are not suitable for larger datasets, such that there are many published datasets which
could not be downloaded without custom manual assistance due to their size.

* Dataset zip packages only include the dataset content, but no metadata. Metadata has to be downloaded
separately in multiple steps to get both the dataset metadata and the file metadata.

* Without downloading the file metadata, there is no way to validate downloaded dataset content, and
validation has to be implemented individually by each user as no common tools exist to validate downloaded
dataset content against downloaded file metadata.

* Management of pre-generated zip packages by the download service has proven to be complex, error prone,
and overly resource and storage intensive, such that only a few of the most recently requested and most
frequently downloaded dataset packages can be maintained persistently at any given time, and there is always
a delay to download dataset content if previously requested dataset zip packages do not already exist,
requiring the user to return to the Etsin service to monitor the package generation process and ultimately
download the package when generated. Only individual file download is always immediately available.

* Each download event, of either a complete dataset zip package, a previously requested folder zip package, or
an individual dataset file, resulted in the generation of a single use token. If the download failed, a
new token had to be generated and provided to the user. No metrics events corresponding to a unique
user requesting and being granted access to a dataset are recorded, only explicit download events; thus,
the accurate tracking of the number of individuals seeking to consume the content of each dataset cannot
be reliably reported.

* Metadata models and encodings are incompatible with emerging requirements to interoperate with EOSC and
other international partnerships and workflows.

## Key Features and Improvements of v3 of the Fairdata Download Service

* A consistent dataset package structure used for all datasets, which bundles the dataset content with metadata,
essential documentation, and validation utilities, and which provides users with a minimally cluttered and approachable
top level organization, containing a prominent README.html which serves as an intuitive initial starting point
for exploring and consuming the dataset package content, including an overview of the dataset package organization,
links to additional documentation, and guidance how to utilize the validation utilities as needed.

* Generation of read-only WebDAV shares for each published dataset, employing the new dataset package structure,
providing efficient access to dataset package content, both via directly mounting the dataset share
as a directory in the user's local filesystem, alleviating the need to fully download the dataset, as well as
supporting the efficient and resilient downloading of the dataset package using tools such as `rclone`.

* Highly efficient dataset content storage without duplication of dataset files through the use of symbolic
links from each dataset package filesystem structure into a read-only mount of the IDA data storage, such that
dataset files are included in and accessible via the dataset share but only reside in the IDA storage, resulting
in very modest storage requirements for the download service itself, even when serving petabytes of dataset
content.

* Dynamically generated zip packages, produced and returned on-demand, alleviating the need to request
package generation, and having to store and manage a cache of generated zip packages by the service,
thereby supporting zip package generation for all datasets regardless of size, where successful download
is limited only by the capacity and stability of the network connection between the service and the user
client.

* Time-limited access tokens are produced each time a unique user is granted access to a dataset, which
are reused across all access methods and requests during the lifespan of the token, providing more accurate
metrics and reporting regarding dataset consumption.

* RO-Crate is used to describe both detached datasets and packaged datasets, providing machine actionable
metadata which is tighly coupled to the dataset content, and which is utilized by EOSC for interoperability
between partners.

## Reference Implementation Features for Eventual Adoption by Metax and Etsin

A number of features are included in v3 of the Fairdata Download Service to serve as reference implementations
of features that eventually should be provided by Metax or Etsin, and once implemented thus can/will be deprecated
and removed:

* Detached dataset RO-Crate metadata which is semantically consistent and mergeable with the dataset package RO-Crate
metadata defined for each dataset share; which eventually should be offered by Metax for all published datasets,
regardless of where the dataset content is stored, as one of the metadata options available for every published dataset,
in addition to Metax DCAT-3 and Datacite.

* ResourceSync manifests, utilized by EOSC for inter-node aggregation, are provided for automated discovery of
detached dataset RO-Crate metadata for all datasets available via the Download Service; which
eventually should be provided by Metax for all published datasets, with RO-Crate links corresponding to the
appropriate Metax URLs for obtaining the detached dataset RO-Crate metadata for each dataset.

* FAIR Signposting in each detached dataset preview page, providing essential dataset details and
links to the detached dataset RO-Create metadata, for use by automated aggregation agents; which eventually
should be included in the Etsin landing page for every published dataset, with RO-Crate links corresponding to the
appropriate Metax URLs for obtaining the detached dataset RO-Crate metadata for each dataset.

## Additional requirements for Fairdata Dataset RO-Crate metadata not required by the RO-Crate standard

The RO-Crate metadata produced for each packaged dataset share and detached dataset include several features
which are compatible with, and even recommended but not strictly mandated by the RO-Crate standard itself, but
which are considered essential for persistently trustworthy and efficient dissemination and consumption of
dataset content:

### For every dataset published in Metax

* There will be a detached dataset RO-Crate metadata definition available from Metax, regardless where the
dataset content is stored and what the dataset access rights are. In the case of restricted datasets where
file metadata may not be shown, file metadata will be omitted from the detached dataset RO-Crate, and a
placeholder notification will be included informing of the omission.

* The `@id` value of the `Dataset` resource in the detached dataset RO-Crate metadata will be the canonical
PID URI of the published dataset.

* The `Dataset` resource designated by the `about` property of `ro-crate-metadata.json` will have a `url` value
corresponding to the globally resolvable canonical URL which will ultimately resolve to the official landing page
of the published dataset and will have a `hasPart` array that includes every file included in the published
dataset.

* The detached dataset RO-Crate metadata will contain a `File` description of every file included in the published dataset,
which will specify the file size in bytes and the SHA-256 checksum of the file, such that the RO-Crate metadata
serves as an exhaustive manifest of the published dataset content.

* The `@id` value of each `File` resource in the detached dataset RO-Crate metadata will be comprised of the
canonical PID URI of the published dataset, with a URI fragment identifier (without initial forward slash)
corresponding to either the relative pathname of the file as stored in some filesystem or the unique file
identifier as stored in some non-hierarchical repository.

E.g.

```json
@graph": [
    {
        "@id": "ro-crate-metadata.json",
        "@type": "CreativeWork",
        "about": { "@id": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045" },
        ...
    },
    {
        "@id": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045",
        "@type": "Dataset",
        "url": "https://doi.org/10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045",
        "hasPart": [
            ...
            { "@id": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#data/penguins.csv" },
            ...
        ],
        ...
    },
    ...
    {
        "@id": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#data/penguins.csv",
        "@type": "File",
        "contentSize": 15241,
        "sha256": "f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93",
        ...
    },
    ...
]
```

### For every dataset published in Metax with data stored in IDA

* There will be dataset package RO-Crate metadata included as part of the dataset share which is a superset
of, and semantically compatible with, the detached dataset RO-Crate metadata, and which will contain
a 'dataset/' part which will correspond to the detached dataset RO-Crate of the published dataset.

* The `Dataset` resource designated by the `about` property of `ro-crate-metadata.json` will have a `url` value
corresponding to the globally resolvable canonical URL which will ultimately resolve to the official landing page
of the published dataset, and will have a `hasPart` array that includes every file included in the dataset package.

* The relationship between the detached dataset RO-Crate and the dataset package RO-Crate will be defined by
specifying that the dataset package RO-Crate `Dataset` resource is `isBasedOn` the published dataset per its
canonical PID and that the `dataset/` part is the `sameAs` the published dataset per its canonical PID.

* The dataset package RO-Crate metadata will contain a `File` description of every file included in the dataset package,
which will specify the file size in bytes and the SHA-256 checksum of the file, such that the RO-Crate metadata
serves as an exhaustive manifest of the dataset package content.

* The description of every `File` resource included in the published dataset will include a `sameAs` property
where the value corresponds to the canonical file `@id` value as specified in the detached dataset RO-Crate.

* The dataset package RO-Crate metadata definition will include a part `#dataset_package_resources` which will
contain as its subparts all files in the dataset package which are not part of the dataset itself, but which are required
for understanding and validating the dataset package; including:

```text
README.html                       # Stub HTML page that redirects to ro-crate-metadata.html
ro-crate-metadata.json            # RO-Crate metadata, including exaustive manifest of file metadata
ro-crate-metadata.html            # RO-Crate Preview of the dataset
ro-crate-metadata.json.sha256     # Contains the SHA-256 checksum of the ro-crate-metadata.json file
validate.sh                       # Validation utility
```

* The dataset package RO-Crate will contain a utility 'validate.sh' which will check that all files in the package
space are valid according to their checksums as specified in ro-crate-metadata.json and that no files not defined in
ro-crate-metadta.json exist in the package space.

E.g.

```json
@graph": [
    {
        "@id": "ro-crate-metadata.json",
        "@type": "CreativeWork",
        "about": { "@id": "./" },
        "mainEntity": { "@id": "dataset/" },
        ...
    },
    {
        "@id": "./",
        "@type": "Dataset",
        "isBasedOn": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045",
        "url": "https://doi.org/10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045",
        "hasPart": [
            { "@id": "dataset/" },
            { "@id": "#dataset_package_resources" }
        ],
        ...
    },
    {
        "@id": "dataset/",
        "@type": "Dataset",
        "sameAs": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045",
        "hasPart": [
            ...
            { "@id": "dataset/data/penguins.csv" },
            ...
        ],
        ...
    },
    {
        "@id": "#dataset_package_resources",
        "@type": "CreativeWork",
        "name": "Dataset Package Resources",
        "description": "Files which are part of the dataset package resources are not part of the published dataset content produced by the attributed creators and contributors, but are metadata, package documentation, validation utilities, and other supporting resources which facilitate the distribution and consumption of the dataset content.",
        "hasPart": [
            { "@id": "README.html" },
            { "@id": "validate.sh" },
            { "@id": "ro-crate-metadata.html" },
            { "@id": "ro-crate-metadata.json" },
            { "@id": "ro-crate-metadata.json.sha256" }
        ]
    }
    ...
    {
        "@id": "dataset/data/penguins.csv",
        "@type": "File",
        "sameAs": "doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#data/penguins.csv",
        "contentSize": 15241,
        "sha256": "f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93",
        ...
    },
    ...
]
```
