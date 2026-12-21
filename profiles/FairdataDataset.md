
# Fairdata Dataset RO-Crate Profile Specification

An RO-Crate which conforms to this profile is a **detached dataset** RO-Crate which, in addition to including all mandatory metadata as defined in this specification, SHOULD include a description of every file included in the dataset content such that the `ro-crate-metadata.json` metadata serves as an exhaustive manifest suitable for rigorous validation of any use copy of the dataset content.

An RO-Crate which conforms to this profile is typically a representation of a published [Fairdata](https://www.fairdata.fi/en) dataset.

An RO-Crate which conforms to this profile typically also conforms to the [Manifest RO-Crate Profile](/profiles/Manifest).

## Fairdata Dataset Metadata Requirements

The **root dataset** is the root data entity which the `ro-crate-metadata.json` is `about`, and MUST have the `@type` `Dataset`.

The root dataset description MUST include the following properties:

* name
* description
* identifier
* url
* author
* publisher
* datePublished
* license

The root dataset description SHOULD include the following properties:

* copyrightHolder

The root dataset `@id` and `identifier` values MUST both correspond to the canonical persistent identifier of the published dataset, which MAY not be directly web resolvable, such as an unadorned DOI or URN.

The root dataset `url` value MUST correspond to a URL which resolves to the official landing page of the published dataset.

All `author`, `copyrightHolder`, `publisher`, and any other actor values SHOULD be either an ORCID URL or a ROR URL.

All date values MUST be in ISO 8601 format `YYYY-MM-DD`.

All datetime values MUST be in ISO 8601 UTC Zulu format `YYYY-MM-DDThh:mm:ssZ`.

All date and datetime values MUST correspond to the relevant date(time) of the published dataset, not the RO-Crate.

All `license` values MUST use the official, canonical URI of the license as specified by the license publisher as the `@id`.

All `license` descriptions SHOULD define a `url` value which resolves to the officially published landing page of the license, and SHOULD include references to all useful alternative representations of the license, such as SPDX URLs.

The root dataset SHOULD have a `hasPart` value which includes all files which are included in the published dataset content.

## Fairdata Dataset File Metadata Requirements

For every file included in the `hasPart` of the root dataset (if any):

Every file MUST have a description, and MUST have the `@type` `File`.

Every file description MUST define the `name` of the file, which SHOULD correspond to a relative pathname of the file within the dataset content scope, and MUST be unique within the dataset content scope.

Every file description MUST define both the `@id` and `identifier` value to correspond to the canonical file URI within the scope of the published dataset, composed of the `@id` value of the `FairdataDataset` joined with a URI fragment component corresponding to the `File` `name` value; i.e. if the `FairdataDataset` `@id` is `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045"` and the `File` `name` is `"rstudio/penguins.Rproj"` then the `File` `@id` MUST be `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#rstudio/penguins.Rproj"`.

Every file description MUST define the `contentSize` of the file in bytes as a plain string corresponding to its minimal canonical base-10 non-negative integer form matching the pattern `^(0|[1-9][0-9]*)$`.

Every file description MUST define the `sha256` checksum of the file as a plain string corresponding to the unadorned SHA-256 checksum hash in canonical lowercase hexadecimal form matching the pattern `^[a-f0-9]{64}$`.
