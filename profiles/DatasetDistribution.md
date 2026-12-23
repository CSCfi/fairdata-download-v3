
# Dataset Distribution RO-Crate Profile Specification

An RO-Crate which conforms to this profile is an **attached dataset** RO-Crate representing a distribution (use copy) of a published dataset which, in addition to including all mandatory metadata as defined in this specification, MUST include a description of every file included in the RO-Crate content such that the `ro-crate-metadata.json` metadata serves as an exhaustive manifest suitable for rigorous validation of any use copy of the RO-Crate content.

An RO-Crate which conforms to this profile automatically also conforms to the same versioned [Manifest RO-Crate Profile](/profiles/Manifest).

## Requirements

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
* hasPart

The root dataset description SHOULD include the following properties:

* copyrightHolder

The root dataset `@id` value MUST be `"./"`.

The root dataset `identifier` value MUST correspond to the canonical persistent identifier of the published dataset, which MAY not be directly web resolvable, such as an unadorned DOI or URN.

The root dataset `url` value MUST correspond to a URL which resolves to the official landing page of the published dataset.

All `author`, `copyrightHolder`, `publisher`, and any other actor values SHOULD be either an ORCID URL or a ROR URL.

All date values MUST be in ISO 8601 format `YYYY-MM-DD`.

All datetime values MUST be in ISO 8601 UTC Zulu format `YYYY-MM-DDThh:mm:ssZ`.

All date and datetime values MUST correspond to the relevant date(time) of the published dataset, not the RO-Crate.

All `license` values MUST use the official, canonical URI of the license as specified by the license publisher as the `@id`.

All `license` descriptions SHOULD define a `url` value which resolves to the officially published landing page of the license, and SHOULD include references to all useful alternative representations of the license, such as SPDX URLs.

The root dataset MUST have a `hasPart` value which includes, directly or indirectly, every file present in the attached dataset RO-Crate directory tree scope, such that the `@id` of each file corresponds to the relative pathname of the file within the attached dataset RO-Crate directory tree scope with no initial forward slash `/`.

The root directory of the attached dataset RO-Crate SHOULD have as few items as possible so that the initial user interaction with the attached dataset RO-Crate content is as intuitively understandable and unintimidating as possible.

### File Metadata Requirements

Every file included in the attached dataset RO-Crate directory tree scope MUST have a description, and MUST have the `@type` `File`, unless explicitly excepted herein.

Every file description MUST define the `@id` of the file as the relative pathname of the file within the attached dataset directory tree scope with no initial forward slash `/`.

Every file description MUST define the `name` of the file which must be unique within the attached dataset RO-Crate directory tree scope.

Every file description MUST define the `contentSize` of the file in bytes as a plain string corresponding to its minimal canonical base-10 non-negative integer form matching the pattern `^(0|[1-9][0-9]*)$`, unless explicitly excepted herein.

Every file description MUST define the `sha256` checksum of the file as a plain string corresponding to the unadorned SHA-256 checksum hash in canonical lowercase hexadecimal form matching the pattern `^[a-f0-9]{64}$`, unless explicitly excepted herein.

For every file included in the published dataset content and present in the attached dataset RO-Crate directory tree scope:

The file description MUST define an `identifier` value which corresponds to the canonical URI of the file within the scope of the published dataset.

The file `identifier` value SHOULD be a URI composed of the canonical persistent identifier of the published dataset joined with a URI fragment component corresponding to the relative pathname of the file within the published dataset scope; i.e. if the canonical persistent identifier of the published dataset is `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045"` and the relative pathname of the file within the published dataset scope is `"rstudio/penguins.Rproj"` then the file `identifier` SHOULD be `"doi:10.23729/fd-9428b6d1-e0a6-3bb6-b98c-a813d9180045#rstudio/penguins.Rproj"`.

The file description SHOULD define an `owl:sameAs` value which corresponds to the canonical URI of the file within the scope of the published dataset, which SHOULD be equal to the file `identifier` value.

### ro-crate-metadata.json

The file `ro-crate-metadata.json` MUST have a description in `ro-crate-metadata.json` where the `@type` is `CreativeWork` as mandated by the RO-Crate specification.

The file `ro-crate-metadata.json` description MUST NOT have any `contentSize`, `sha256`, or other technical file metadata properties defined such that their values are dependent on the serialization or storage characteristics of the `ro-crate-metadata.json` file where the values might change when the file contents or storage state changes.

### ro-crate-metadata.json.sha256

The file `ro-crate-metadata.json.sha256` MUST exist and MUST NOT have a description in `ro-crate-metadata.json`.

The file `ro-crate-metadata.json.sha256` MUST contain exactly and only the checksum of the `ro-crate-metadata.json` file as a plain string corresponding to the unadorned SHA-256 checksum hash in canonical lowercase hexadecimal form matching the pattern `^[a-f0-9]{64}$`.

### ro-crate-metadata.json.sha256.asc

The file `ro-crate-metadata.json.sha256.asc` MAY exist and MUST NOT have a description in `ro-crate-metadata.json`.

The file `ro-crate-metadata.json.sha256.asc`, if present, MUST contain a detached digital signature authenticating the exact byte contents of `ro-crate-metadata.json.sha256` as produced by a cryptographic signing mechanism agreed upon by the publisher and relying parties.

The file `ro-crate-metadata.json.sha256.asc`, if present, MUST be disregarded by the validation process and only used to authenticate the `ro-crate-metadata.json.sha256` file against the signature contained therein.

It is not expected that a `ro-crate-metadata.json.sha256.asc` file would be included as part of any persistently stored attached RO-Crate in most scenarios, but would be obtained separately from a trusted agency associated with the service in which the RO-Crate is stored.

This profile does not mandate a specific signing algorithm, key format, or signature serialization; verifiers MUST rely on out-of-band trust policy and issuer configuration to determine supported signature formats and key validity.

### ro-crate-preview.html

The file `ro-crate-preview.html` SHOULD exist and SHOULD provide a platform-portable, static, human-readable summary of the dataset; ideally describing the nature and organization of the dataset content and any included utilities (as specified below).

### README.html

If the file `ro-crate-preview.html` exists, the file `README.html` SHOULD exist and MUST simply redirect to `ro-crate-preview.html`, providing a more user-friendly and intuitive call-to-action and entry point into the dataset metadata, content, and related documentation.

If the file `README.html` exists, it MUST have a description as specified herein for all files included in the RO-Crate and MUST be included in the `hasPart` list of the root dataset.

### Utilities

One or more utility scripts MAY exist in the attached dataset RO-Crate which are not part of the primary dataset content.

Every included utility script SHOULD be located in an explicit `utilities/` subdirectory.

Every included utility script MUST have a description in `ro-crate-metadata.json` as specified herein for all files included in the RO-Crate and MUST be included in the `hasPart` list of the root dataset.

Every included utility script SHOULD NOT require the installation of additional software components which are not present by default in a typical desktop configuration for the platform for which it is intended.

#### Validation Utilities

One or more validation utility script variants covering a range of relevant operating systems and environments SHOULD be provided and SHOULD be located in an explicit `utilities/` subdirectory.

Every validation utility script variant SHOULD have a file name which matches the pattern `validate.*`.

Every validation utility script variant MUST validate the complete contents of the attached dataset RO-Crate directory tree scope, based on the manifest details provided by the `ro-crate-metadata.json` file and the `ro-crate-metadata.json.sha256` checksum.

Every validation utility script variant MUST, by default:

* Verify that the `ro-crate-metadata.json` file is valid based on the checksum stored in `ro-crate-metadata.json.sha256`
* Verify that every file of `@type` `File` described in `ro-crate-metadata.json` is present
* Verify that every file present which is described in `ro-crate-metadata.json` matches the `sha256` checksum specified in its description in `ro-crate-metadata.json`
* Verify that there are no files present which do not have a description in `ro-crate-metadata.json`, excluding the files `ro-crate-metadata.json.sha256` and `ro-crate-metadata.json.sha256.asc`

Every validation utility script variant MUST report all errors accordingly, else the script MUST report that the use copy is valid.
