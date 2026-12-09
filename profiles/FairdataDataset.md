
# Fairdata Dataset RO-Crate Profile Specification

A `FairdataDataset` is a detached `Dataset` RO-Crate which, in addition to including all manditory metadata as defined in this specification, typically includes descriptions of every `File` included in the dataset content which define the `name`, `contentSize` in bytes, and `sha256` checksum of each file, such that the RO-Crate metadata can serve as an exhaustive manifest of the dataset content suitable for rigorous validation of any use-copy of the dataset content.

A `FairdataDataset` is typically a representation of a published [Fairdata](https://www.fairdata.fi/en) dataset.

## Fairdata Dataset Metadata Requirements

The metadata description of the `FairdataDataset` MUST include the following properties:

* name
* description
* datePublished
* identifier
* url
* author
* copyrightHolder
* publisher
* license

The `FairdataDataset` `@id` and `identifier` values MUST both correspond to the canonical persistent identifier of the published dataset, which MAY not be directly web resolvable, such as an unadorned DOI or URN.

The `FairdataDataset` `url` value MUST correspond to a URL which resolves to the official landing page of the published dataset.

All `FairdataDataset` `author`, `copyrightHolder`, `publisher`, and any other actor values SHOULD be either an Orchid URL or a ROR URL.

All `FairdataDataset` date values MUST be in ISO 8601 format `YYYY-MM-DD`.

All `FairdataDataset` datetime values MUST be in ISO 8601 UTC Zulu format `YYYY-MM-DDThh:mm:ssZ`.

All `FairdataDataset` date and datetime values MUST correspond to the relevant date(time) of the published dataset, not the RO-Crate.

All `FairdataDataset` `license` values MUST use the official, canonical URI of the license as specified by the license publisher as the `@id`.

All `FairdataDataset` `license` descriptions SHOULD define a `url` value which resolves to the officially published landing page of the license, and SHOULD include references to all useful alternative representations of the license, such as SPDX URLs.

The `FairdataDataset` SHOULD have a `hasPart` value which includes all files which are included in the published dataset content.

## Fairdata Dataset File Metadata Requirements

For every `File` included in the `hasPart` of the `FairdataDataset` (if any):

Every `FairdataDataset` `File` description MUST define the `name` of the file, which SHOULD correspond to a relative pathname of the file within the dataset content scope, and MUST be unique within the dataset content scope.

Every `FairdataDataset` `File` description MUST define both the `@id` and `identifier` value to correspond to the canonical file URI within the scope of the published dataset, composed of the `@id` value of the `FairdataDataset` joined with a URI fragment component corresponding to the `File` `name` value; i.e. if the `FairdataDataset` `@id` is `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045"` and the `File` `name` is `"rstudio/penguins.Rproj"` then the `File` `@id` MUST be `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#rstudio/penguins.Rproj"`.

Every `FairdataDataset` `File` description MUST define the `contentSize` of the file in bytes.

Every `FairdataDataset` `File` description MUST define the `sha256` checksum of the file.
