
# Fairdata Dataset Distribution RO-Crate Profile Specification

An RO-Crate which conforms to this profile is an **attached dataset** RO-Crate which encapsulates as its main entity the content of a published dataset, and which in addition to including all mandatory metadata as defined in this specification, MUST include a description of every file included in the attached dataset RO-Crate content such that the `ro-crate-metadata.json` metadata serves as an exhaustive manifest suitable for rigorous validation of any use copy of the RO-Crate content.

An RO-Crate which conforms to this profile is typically derived from a detached dataset RO-Crate which conforms to the [FairdataDataset RO-Crate Profile](/profiles/FairdataDataset) and which describes a published [Fairdata](https://www.fairdata.fi/en) dataset and its content, and when so derived MUST be a perfect superset of the published dataset content, and its metadata MUST be semantically consistent with that of the detached dataset RO-Crate from which it is derived.

An RO-Crate which conforms to this profile automatically also conforms to the same versioned [Manifest RO-Crate Profile](/profiles/Manifest).

## Requirements

The **root dataset** is the root data entity which the `ro-crate-metadata.json` is `about`, and MUST have the `@type` `Dataset`.

The **main entity dataset** is the data entity which is defined as the `mainEntity` of the root dataset, and MUST have the `@type` `Dataset`.

The root dataset description MUST include the following properties:

* name
* description
* url
* author
* publisher
* datePublished
* license
* hasPart
* mainEntity
* isBasedOn

The root dataset description SHOULD include the following properties:

* copyrightHolder

The root dataset `@id` value MUST be `"./"`.

The root dataset `url` value MUST correspond to a URL which resolves to the official landing page of the published dataset.

All `author`, `copyrightHolder`, `publisher`, and any other actor values SHOULD be either an ORCID URL or a ROR URL.

All date values MUST be in ISO 8601 format `YYYY-MM-DD`.

All datetime values MUST be in ISO 8601 UTC Zulu format `YYYY-MM-DDThh:mm:ssZ`.

All date and datetime values MUST correspond to the relevant date(time) of the published dataset, not the RO-Crate.

All `license` values MUST use the official, canonical URI of the license as specified by the license publisher as the `@id`.

All `license` descriptions SHOULD define a `url` value which resolves to the officially published landing page of the license, and SHOULD include references to all useful alternative representations of the license, such as SPDX URLs.

If the attached dataset RO-Crate is derived from a detached dataset RO-Crate which conforms to the `FairdataDataset` profile, then the following requirements also apply:

The root dataset `name` value MUST equal the `name` value of the detached dataset RO-Crate from which it is derived, with the following appended: `" (Fairdata Dataset Distribution)"`.

The root dataset `description` value MUST equal the `description` value of the detached dataset RO-Crate from which it is derived, with the following appended: `"\n\n(Includes dataset distribution resources which are not part of the originally published dataset)"`.

The root dataset `url` value MUST equal the `url` value of the detached dataset RO-Crate from which it is derived.

The root dataset `creator` (and any other actor), `copyrightHolder`, `publisher`, and `license` values MAY be different from what is defined for the detached dataset RO-Crate from which it is derived.

The root dataset `mainEntity` value MUST be `{ "@id": "dataset/" }`.

The root dataset `isBasedOn` value MUST be equal to the canonical persistent identifier of the published dataset corresponding to the main entity dataset.

The root directory of the attached dataset RO-Crate SHOULD have as few items as possible so that the initial user interaction with the attached dataset RO-Crate content is as intuitively understandable and unintimidating as possible.

### File Metadata Requirements

Every file included in the attached dataset RO-Crate directory tree scope MUST have a description, and MUST have the `@type` `File`, unless explicitly excepted herein.

Every file description MUST define the `@id` of the file as the relative pathname of the file within the attached dataset RO-Crate directory tree scope with no initial forward slash `/`.

Every file description MUST define the `name` of the file which must be unique within the attached dataset RO-Crate directory tree scope.

Every file description MUST define the `contentSize` of the file in bytes as a plain string corresponding to its minimal canonical base-10 non-negative integer form matching the pattern `^(0|[1-9][0-9]*)$`, unless explicitly excepted herein.

Every file description MUST define the `sha256` checksum of the file as a plain string corresponding to the unadorned SHA-256 checksum hash in canonical lowercase hexadecimal form matching the pattern `^[a-f0-9]{64}$`, unless explicitly excepted herein.

### Main Entity Dataset Requirements

The content of the published dataset corresponding to the main entity dataset MUST be exclusively and fully contained within the `dataset/` subdirectory.

The metadata of the main entity dataset MUST conform to the same versioned [FairdataDataset RO-Crate Profile](/profiles/FairdataDataset), unless specified otherwise herein.

The main entity dataset MUST have a `hasPart` value which includes every file included in the published dataset content, and each such file must be located within the `dataset/` subdirectory.

If the attached dataset RO-Crate is derived from a detached dataset RO-Crate which conforms to the `FairdataDataset` profile, then the following requirements also apply:

The main entity dataset `hasPart` value must correspond to the exact same set of files as that of the root dataset `hasPart` value of the detached dataset RO-Crate from which the attached dataset RO-Crate is derived, based on the `owl:sameAs` equivalence relations as specified below.

### Main Entity Dataset File Metadata Requirements

In addition to the file metadata requirements specified above:

Every main entity dataset file description MUST define the `@id` of the file as the relative pathname of the file within the attached dataset RO-Crate starting with `dataset/`.

Every main entity dataset file description MUST define the `name` of the file, which should correspond to the relative pathname of the file within the published dataset scope, excluding the `dataset/` prefix.

If the attached dataset RO-Crate is derived from a detached dataset RO-Crate which conforms to the `FairdataDataset` profile, then the following requirements also apply:

Every main entity dataset file description MUST define both an `identifier` and an `owl:sameAs` value which corresponds to the canonical URI of the file which is equal to the `@id` of the file in the detached dataset RO-Crate from which the attached dataset RO-Crate is derived.

Every main entity dataset file description MUST define the `name`, `contentSize`, and `sha256` of the file to be equal to the values defined for the same file in the detached dataset RO-Crate from which the attached dataset RO-Crate is derived.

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

The file `ro-crate-preview.html` MUST exist and MUST provide a platform-portable, static, human-readable summary of the dataset; ideally describing the nature and organization of the dataset content and any included utilities (as specified below).

### README.html

The file `README.html` MUST exist and MUST simply redirect to `ro-crate-preview.html`, providing a more user-friendly and intuitive call-to-action and entry point into the dataset metadata, content, and related documentation.

The file `README.html` MUST have a description as specified herein for all files included in the RO-Crate and MUST be included in the `hasPart` list of the root dataset.

### Utilities

One or more utility scripts MAY exist in the attached dataset RO-Crate which are not part of the primary dataset content.

Every included utility script MUST be located in an explicit `utilities/` subdirectory.

Every included utility script MUST have a description in `ro-crate-metadata.json` as specified herein for all files included in the RO-Crate and MUST be included in the `hasPart` list of the root dataset.

Every included utility script SHOULD NOT require the installation of additional software components which are not present by default in a typical desktop configuration for the platform for which it is intended.

#### Validation Utilities

One or more validation utility script variants covering a range of relevant operating systems and environments MUST be provided and MUST be located in an explicit `utilities/` subdirectory.

Every validation utility script variant MUST have a file name which matches the pattern `validate.*`.

Every validation utility script variant MUST validate the complete contents of the attached dataset RO-Crate directory tree scope, based on the manifest details provided by the `ro-crate-metadata.json` file and the `ro-crate-metadata.json.sha256` checksum.

Every validation utility script variant MUST, by default:

* Verify that the `ro-crate-metadata.json` file is valid based on the checksum stored in `ro-crate-metadata.json.sha256`
* Verify that every file of `@type` `File` described in `ro-crate-metadata.json` is present
* Verify that every file present which is described in `ro-crate-metadata.json` matches the `sha256` checksum specified in its description in `ro-crate-metadata.json`
* Verify that there are no files present which do not have a description in `ro-crate-metadata.json`, excluding the files `ro-crate-metadata.json.sha256` and `ro-crate-metadata.json.sha256.asc`

Every validation utility script variant MUST report all errors accordingly, else the script MUST report that the use copy is valid.
