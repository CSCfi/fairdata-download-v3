
# Dataset Distribution RO-Crate Profile Specification

A `DatasetDistribution` is an attached `Dataset` RO-Crate containing a distribution (use-copy) of a published dataset which, in addition to including all manditory metadata as defined in this specification, includes descriptions of every `File` included in the dataset content which define the `name`, `contentSize` in bytes, and `sha256` checksum of each file, such that the RO-Crate metadata provides an exhaustive manifest suitable for rigorous validation of any use-copy of the dataset content.

## Dataset Distribution Metadata Requirements

The metadata description of the `DatasetDistribution` MUST include the following properties:

* name
* description
* datePublished
* identifier
* url
* author
* copyrightHolder
* publisher
* license
* hasPart

The `DatasetDistribution` `@id` value MUST be `"./"`.

The `DatasetDistribution` `identifier` value MUST correspond to the canonical persistent identifier of the published dataset, which MAY not be directly web resolvable, such as an unadorned DOI or URN.

The `DatasetDistribution` `url` value MUST correspond to a URL which resolves to the official landing page of the published dataset.

All `DatasetDistribution` `author`, `copyrightHolder`, `publisher`, and any other actor values SHOULD be either an Orchid URL or a ROR URL.

All `DatasetDistribution` date values MUST be in ISO 8601 format `YYYY-MM-DD`.

All `DatasetDistribution` datetime values MUST be in ISO 8601 UTC Zulu format `YYYY-MM-DDThh:mm:ssZ`.

All `DatasetDistribution` date and datetime values MUST correspond to the relevant date(time) of the published dataset, not the RO-Crate.

All `DatasetDistribution` `license` values MUST use the official, canonical URI of the license as specified by the license publisher as the `@id`.

All `DatasetDistribution` `license` descriptions SHOULD define a `url` value which resolves to the officially published landing page of the license, and SHOULD include references to all useful alternative representations of the license, such as SPDX URLs.

The `DatasetDistribution` MUST have a `hasPart` value which includes, directly or indirectly, every file present in the attached dataset directory scope, such that the `@id` of each file corresponds to the relative pathname of the file within the attached dataset directory scope with no initial forward slash `/`, and the file resource description defines the `@type` of the resource as `File`.

The root directory of a `DatasetDistribution` SHOULD have as few items as possible so that the initial user interaction with the attached dataset content is as intuitively understandable and unintimidating as possible.

## Dataset Distribution File Metadata Requirements

Every file resource included in the attached dataset directory scope must have a `File` description.

Every `DatasetDistribution` `File` description MUST define the `@id` of the file as the relative pathname of the file within the attached dataset directory scope with no initial forward slash `/`.

Every `DatasetDistribution` `File` description MUST define the `name` of the file which must be unique within the attached dataset directory scope.

Every `DatasetDistribution` `File` description MUST define the `contentSize` of the file in bytes.

Every `DatasetDistribution` `File` description MUST define the `sha256` checksum of the file.

For every file resource included in the published dataset content and present in the attached dataset directory scope:

The `DatasetDistribution` `File` description MUST define an `identifier` value which corresponds to the canonical URI of the file within the scope of the published dataset.

The `FairdataDataset` `File` `identifier` value SHOULD be a URI composed of the canonical persistent identifier of the published dataset joined with a URI fragment component corresponding to relative pathname the file within the published dataset scope; i.e. if the canonical persistent identifier of the published dataset is `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045"` and the relative pathname of the file within the published dataset scope is `"rstudio/penguins.Rproj"` then the `File` `identifier` SHOULD be `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#rstudio/penguins.Rproj"`.

The `DatasetDistribution` `File` description SHOULD define an `owl:sameAs` value which corresponds to the canonical URI of the file within the scope of the published dataset, which SHOULD be equal to the `File` `identifier` value.

## ro-crate-preview.html

The file `ro-crate-preview.html` MAY exist and SHOULD provide a platform-portable, static, human-readable summary of the dataset.

If an `ro-crate-preview.html` file exists, it MUST be included in the `hasPart` listing of the `DatasetDistribution` and MUST have a `File` description which specifies its `name`, `contentSize` in bytes, and `sha256` checksum.

## validate.sh

The file `validate.sh` MAY exist and SHOULD be a highly portable script which validates the full content of the `DatasetDistribution` use-copy directory tree, based on the manifest details provided by the `ro-crate-metadata.json` file and the `ro-crate-metadata.json.sha256` checksum.

The script MUST:

* verify that the `ro-crate-metadata.json` file is valid based on the checksum stored in `ro-crate-metadata.json.sha256`
* verify that every `File` resource described in `ro-crate-metadata.json` is present
* verify that every `File` resource present matches the checksum specified in its description in `ro-crate-metadata.json`
* verify that there are no files present which do not have a `File` resource description in `ro-crate-metadata.json`

Any errors MUST be reported by the script accordingly, else the script MUST report that the use copy is valid.

If a `validate.sh` file exists, it MUST be included in the `hasPart` listing of the `DatasetDistribution` and MUST have a `File` description which specifies its `name`, `contentSize` in bytes, and `sha256` checksum.

## ro-crate-metadata.json.sha256

The file `ro-crate-metadata.json.sha256` MUST exist and MUST contain exactly and only the unadorned SHA-256 checksum for the `ro-crate-metadata.json` file, enabling rigorous validation of every file in the RO-Crate filesystem scope against a checksum, including the `ro-crate-metadata.json` file.

The file `ro-crate-metadata.json.sha256` MUST be included in the `hasPart` listing of the `DatasetDistribution` and MUST have a `File` description which specifies its `name`.

The file `ro-crate-metadata.json.sha256` MUST NOT have any `contentSize` or `sha256` values defined in its `File` description.
