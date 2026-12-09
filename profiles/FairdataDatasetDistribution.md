
# Fairdata Dataset Distribution RO-Crate Profile Specification

A `FairdataDatasetDistribution` is an attached `Dataset` RO-Crate which encapsulates as its `mainEntity` the content of a published `Dataset` which conforms to the [`FairdataDataset` RO-Crate profile](/profiles/FairdataDataset), and which in addition to including all manditory metadata as defined in this specification, includes descriptions of every `File` included in the `mainEntity` dataset content, and all auxiliary distribution resource files, which define the `name`, `contentSize` in bytes, and `sha256` checksum of each file, such that the RO-Crate metadata provides an exhaustive manifest suitable for rigorous validation of any use-copy of the dataset content.

A `FairdataDatasetDistribution` is typically derived from a `FairdataDataset` representation of a published [Fairdata](https://www.fairdata.fi/en) dataset, and when so derived MUST be a perfect superset of the published dataset content described by the `FairdataDataset`, and its metadata MUST be semantically consistent with the `FairdataDataset` from which it is derived.

## Fairdata Dataset Distribution Metadata Requirements

The metadata description of the `FairdataDatasetDistribution` MUST include the following properties:

* name
* description
* datePublished
* isBasedOn
* url
* author
* copyrightHolder
* publisher
* license
* hasPart

The `FairdataDatasetDistribution` `@id` value MUST be `"./"`.

The `FairdataDatasetDistribution` `url` value MUST correspond to a URL which resolves to the official landing page of the published dataset.

All `FairdataDatasetDistribution` `author`, `copyrightHolder`, `publisher`, and any other actor values SHOULD be either an Orchid URL or a ROR URL.

All `FairdataDatasetDistribution` date values MUST be in ISO 8601 format `YYYY-MM-DD`.

All `FairdataDatasetDistribution` datetime values MUST be in ISO 8601 UTC Zulu format `YYYY-MM-DDThh:mm:ssZ`.

All `FairdataDatasetDistribution` date and datetime values MUST correspond to the relevant date(time) of the published dataset, not the RO-Crate.

All `FairdataDatasetDistribution` `license` values MUST use the official, canonical URI of the license as specified by the license publisher as the `@id`.

All `FairdataDatasetDistribution` `license` descriptions SHOULD define a `url` value which resolves to the officially published landing page of the license, and SHOULD include references to all useful alternative representations of the license, such as SPDX URLs.

If the `FairdataDatasetDistribution` is derived from a detached `FairdataDataset`, then the following requirements also apply:

The `FairdataDatasetDistribution` `name` value MUST equal the `name` value of the detached `FairdataDataset` from which it is derived, with the following appended: `" (Fairdata Dataset Distribution)"`.

The `FairdataDatasetDistribution` `description` value MUST equal the `description` value of the detached `FairdataDataset` from which it is derived, with the following appended: `"\n\n(Includes dataset distribution resources which are not part of the originally published dataset)"`.

The `FairdataDatasetDistribution` `url` value MUST equal the `url` value of the detached `FairdataDataset` from which it is derived.

The `FairdataDatasetDistribution` `creator` (and any other actor), `copyrightHolder`, `publisher`, and `license` values MAY be different from what is defined for the detached `FairdataDataset` from which it is derived.

## Fairdata Dataset Distribution Root Organization

The `FairdataDatasetDistribution` MUST have a `hasPart` value which contains the following:

    "hasPart": [
        "README.html",
        "dataset/",
        "ro-crate-preview.html",
        "ro-crate-metadata.json.sha256",
        "validate.sh"
    ]

The root directory of a `FairdataDatasetDistribution` SHOULD have as few items as possible so that the initial user interaction with the attached dataset content is as intuitively understandable and unintimidating as possible.

The root directory of a `FairdataDatasetDistribution` SHOULD consist of only six items, namely the five items included in the minimally required `hasPart` list specified above and the `ro-crate-metadata.json` file.

All files included in a `FairdataDatasetDistribution` (except for `ro-crate-metadata.json.sha256`) MUST have a `File` description in `ro-crate-metadata.json` which includes an `@id` corresponding to the relative pathname of the file within the root scope of the attached dataset RO-Crate, a `name`, the `contentSize` in bytes, and the `sha256` checksum of the file.

## Main Entity FairdataDataset

The `FairdataDatasetDistribution` MUST define one and only one `mainEntity` which corresponds to the encapsulated published dataset.

The `FairdataDatasetDistribution` `mainEntity` value MUST be exactly `{ "@id": "dataset/" }`

The `FairdataDatasetDistribution` `isBasedOn` value MUST be equal to the canonical persistent dataset identifier of the published dataset corresponding to the `mainEntity` `FairdataDataset`.

The content of the published dataset corresponding to the `mainEntity` `FairdataDatset` MUST be exclusively and fully contained within a `dataset/` subdirectory.

## Main Entity Fairdata Dataset Metadata Requirements

The metadata of the `mainEntity` `FairdataDataset` MUST conform to the [`FairdataDataset` RO-Crate profile](/profiles/FairdataDataset), unless specified otherwise herein.

The `mainEntity` `FairdataDataset` MUST have a `hasPart` list which includes every file included in the published dataset content, and which must exist in the `dataset/` subdirectory.

## Main Entity Fairdata Dataset File Metadata Requirements

Every `mainEntity` `FairdataDataset` `File` description MUST define the `@id` of the file as the relative pathname of the file within the attached dataset RO-Crate starting with `dataset/`.

Every `mainEntity` `FairdataDataset` `File` description MUST define the `name` of the file, which should correspond to the relative pathname of the file within the published dataset scope, excluding the `dataset/` prefix.

Every `mainEntity` `FairdataDataset` `File` description MUST define the `contentSize` of the file in bytes.

Every `mainEntity` `FairdataDataset` `File` description MUST define the `sha256` checksum of the file.

If the `FairdataDatasetDistribution` is derived from a detached `FairdataDataset`, then the following requirements also apply:

The contents of the `hasPart` of the `mainEntity` `FairDataset` must be identical to that of the `FairDataset` from which the `FairdataDatasetDistribution` is derived.

Every `mainEntity` `FairdataDataset` `File` description MUST define both an `identifier` and an `owl:sameAs` value which corresponds to the canonical URI of the file which is equal to the `@id` of the file in the detached `Dataset` RO-Crate representation of the `FairdataDataset` from which the `FairdataDatasetDistribution` is derived.

Every `mainEntity` `FairdataDataset` `File` description MUST define the `name`, `contentSize`, and `sha256` of the file to be equal to the values defined for the same file in the `FairdataDataset` from which the `FairdataDatasetDistribution` is derived.

## Fairdata Dataset Distribution Auxiliary Files

A `FairdataDatasetDistribution` MUST include the following and only the following auxiliary files in the root of the RO-Crate:

### ro-crate-metadata.json.sha256

The file `ro-crate-metadata.json.sha256` MUST contain exactly and only the unadorned SHA-256 checksum for the `ro-crate-metadata.json` file, enabling rigorous validation of every file in the RO-Crate filesystem scope against a checksum.

### ro-crate-preview.html

The file `ro-crate-preview.html` MUST provide a platform-portable, static, human-readable summary of the dataset, as well as an overview of the RO-Crate filesystem organization and validation guidance.

### README.html

The file `README.html` MUST simply redirect to `ro-crate-preview.html`, providing a more user-friendly and intuitive entry point to the dataset metadata and documentation.

### validate.sh

The file `validate.sh` MUST be a highly portable script which validates the full content of the `FairdataDatasetDistribution` use-copy directory tree, based on the manifest details provided by the `ro-crate-metadata.json` file and the `ro-crate-metadata.json.sha256` checksum.

The script MUST:

* verify that the `ro-crate-metadata.json` file is valid based on the checksum stored in `ro-crate-metadata.json.sha256`
* verify that every `File` resource described in `ro-crate-metadata.json` is present
* verify that every `File` resource present matches the checksum specified in its description in `ro-crate-metadata.json`
* verify that there are no files present which do not have a `File` resource description in `ro-crate-metadata.json`

Any errors MUST be reported by the script accordingly, else the script MUST report that the use copy is valid.

## Auxiliary File Metadata Requirements

Every auxiliary `File` description MUST define the `name` of the file, which should correspond to the filename of the file within the root scope, with no path.

Every auxiliary `File` description (except for `ro-crate-metadata.json.sha256`) MUST define the `contentSize` of the file in bytes.

Every auxiliary `File` description (except for `ro-crate-metadata.json.sha256`) MUST define the `sha256` checksum of the file.
