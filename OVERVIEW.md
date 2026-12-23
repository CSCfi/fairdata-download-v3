
# Overview

This document provides an overview of the motivations for and the key features of v3
the Fairdata Download Service.

## Key Deficiencies of v2 of the Fairdata Download Service

There are several identified deficiencies in v2 of the Fairdata Download service which have resulted
in an suboptimal user experience and cumbersome management overhead, all of which are resolved in
v3 of the service:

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

The deficiencies of v2 of the service are resolved in v3 of the service by the following key features and improvements:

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

* RO-Crate is used to describe both detached datasets and attached dataset packages, providing machine actionable
metadata which is tighly coupled to the dataset content, and which is utilized by EOSC for interoperability
between partners.

## Features for Metadata Discovery and Syndication

The new download service provides the following functionality for metadata discovery and syndication:

* Detached dataset RO-Crate metadata which is semantically consistent and mergeable with the attached dataset RO-Crate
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

The RO-Crate metadata produced for each detached dataset and attached dataset package include several features
which are compatible with, and even recommended but not strictly mandated by the RO-Crate standard itself, but
which are considered essential for persistently trustworthy and efficient dissemination and consumption of
dataset content:

### Requirements for every detached dataset RO-Crate

Detached dataset RO-Crates must conform to the following RO-Crate Profiles:

[https://download.fairdata.fi/profiles/Manifest](https://download.fairdata.fi/profiles/Manifest)

[https://download.fairdata.fi/profiles/FairdataDataset](https://download.fairdata.fi/profiles/FairdataDataset)

### Requirements for every attached dataset RO-Crate

Attached dataset RO-Crates must conform to the following RO-Crate Profiles:

[https://download.fairdata.fi/profiles/Manifest](https://download.fairdata.fi/profiles/Manifest)

[https://download.fairdata.fi/profiles/FairdataDatasetDistribution](https://download.fairdata.fi/profiles/FairdataDatasetDistribution)
