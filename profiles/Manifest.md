
# Manifest RO-Crate Profile Specification

An RO-Crate which conforms to this profile MUST include a description of every file included in the RO-Crate contents such that the `ro-crate-metadata.json` file serves as an exhaustive manifest suitable for rigorous validation of any copy of the RO-Crate.

An **attached** RO-Crate which conforms to this profile MUST include the special file `ro-crate-metadata.json.sha256` in the root directory of the attached RO-Crate, as detailed below.

## Manifest File Metadata Requirements

Every file included in the RO-Crate MUST have a description in the `ro-crate-metadata.json` file where the `@type` is `File`.

Every file description in the `ro-crate-metadata.json` file, except for the special file `ro-crate-metadata.json.sha256`, MUST define the `sha256` checksum of the file as a simple string value containing an unadorned form of an SHA-256 checksum hash.

Every file description in the `ro-crate-metadata.json` file, except for the special file `ro-crate-metadata.json.sha256`, MUST define the `contentSize` of the file in bytes as a simple string value containing a minimal canonical base-10 non-negative integer form (`"0"` or `[1-9][0-9]*`).

## ro-crate-metadata.json.sha256

Within an attached RO-Crate:

The file `ro-crate-metadata.json.sha256` MUST have a description in the `ro-crate-metadata.json` file where the `@type` is `File`.

The file `ro-crate-metadata.json.sha256` description in the `ro-crate-metadata.json` file MUST NOT have any `contentSize`, `sha256` or other technical file metadata properties defined such that their values are dependent on the serialization or storage characteristics of the `ro-crate-metadata.json.sha256` file.

The file `ro-crate-metadata.json.sha256` MUST contain exactly and only the unadorned SHA-256 checksum hash of the `ro-crate-metadata.json` file.

## Purpose and Benefits of the Manifest Profile

The Manifest RO-Crate Profile enables both structural validation and full content integrity validation of an RO-Crate copy, ensuring that it is a bit-perfect representation of the described content such that:

* Every file described in `ro-crate-metadata.json` is present
* Every file present matches the characteristics specified in its description in `ro-crate-metadata.json`
* There are no files present which do not have a description in `ro-crate-metadata.json`

Full content integrity validation using the specified SHA-256 checksums is the definitive means of verifying the integrity of each individual file.

More efficient validation using only content sizes is also possible with storage platforms that independently provide protection against physical data corruption (bit rot), such as resilient storage systems employing integrity validation and self-healing mechanisms. In such environments, regularly scheduled validation using only content sizes provides an efficient means of verifying RO-Crate completeness and detecting unintended changes to the RO-Crate's file inventory without requiring the potentially substantial I/O and computational overhead associated with reading and calculating checksums for every file; which becomes increasingly expensive as the number of files and content volume increases.

Validation using only content sizes MUST NOT be considered a substitute for full content integrity validation using checksums when operating on storage systems that do not independently provide protection against physical data corruption, or when validating transferred, migrated, or otherwise untrusted copies of an RO-Crate.

### Use of the Manifest Profile vs BagIt

The Manifest RO-Crate Profile offers several improvements over conventional RO-Crate solutions utilizing BagIt:

1 - Minimal impact on RO-Crate organization and complexity

Only the single `ro-crate-metadata.json.sha256` file is introduced into an attached RO-Crate structure, minimizing additional complexity and cognitive load resulting from embedding the RO-Crate contents within a BagIt organization, which may be unintuitive to users and distract from the primary contents of the RO-Crate.

Because the special `ro-crate-metadata.json.sha256` file shares the same `ro-crate-` prefix as all other RO-Crate meta-files, it is more easily disregarded by users only interested in the primary content of the RO-Crate rather than its technical definition and structure.

2 - A definitive bootstrapping starting point for validation

BagIt uses separate payload and tag manifests to describe and verify package contents. Although its tag-manifest mechanism avoids recursive checksum dependencies, it does not provide a single, self-contained checksum file that establishes the integrity of the complete manifest details without external knowledge and interpretation.

The Manifest RO-Crate Profile instead establishes an unambiguous starting point for the validation process:

* The `ro-crate-metadata.json.sha256` file contains exactly one unadorned checksum hash
* That checksum identifies the expected contents of the `ro-crate-metadata.json` file
* The `ro-crate-metadata.json` file describes every other file in the RO-Crate, including its expected content size and SHA-256 checksum
* Once the `ro-crate-metadata.json` file has been verified, its contents provide the authoritative basis for validating the remainder of the RO-Crate copy

The `ro-crate-metadata.json.sha256` file therefore acts as a simple, definitive bootstrap for the entire validation process.

Because it contains only one checksum, there are no additional entries, dependencies, or recursive checksum considerations. Any alteration to the checksum file itself will cause validation against the `ro-crate-metadata.json` file to fail.

3 - A single, efficient point for digital signing

Rather than having to sign multiple manifest, metadata, or content files, a digital signature need only be applied to the single `ro-crate-metadata.json.sha256` file, e.g.

    gpg --detach-sign --armor --output ro-crate-metadata.json.sha256.asc ro-crate-metadata.json.sha256

This provides a clear and robust chain of trust:

a. Verify the digital signature `ro-crate-metadata.json.sha256.asc` of the `ro-crate-metadata.json.sha256` file

b. Verify that the checksum contained in `ro-crate-metadata.sha256` matches that of the `ro-crate-metadata.json` file

c. Use the authenticated and validated `ro-crate-metadta.json` file to validate the remainder of the RO-Crate copy

Because the `ro-crate-metadata.json` file contains the exhaustive file inventory and the checksums of all other files, signing the single, small `ro-crate-metadata.json.sha256` file effectively authenticates the complete manifest, and through validation the entire RO-Crate copy, providing the following practical benefits:

* Minimal signing overhead, irrespective of content size
* A single, unambiguous object to sign and authenticate
* Simplified signature validation and management
* No need to sign individual content files or multiple manifest files
* Independence from the underlying storage or transfer mechanism

Digital signing is of course optional, allowing use of the Manifest Profile whether or not cryptographic authentication is required.

## Validation of RO-Crates with Manifest

The full validation process applied to a copy of an RO-Crate which conforms to this profile MUST:

* Verify that the `ro-crate-metadata.json` file is valid based on the checksum stored in `ro-crate-metadata.json.sha256`
* Verify that every file of `@type` `File` described in `ro-crate-metadata.json` is present
* Verify that every file present matches the `sha256` checksum specified in its description in `ro-crate-metadata.json`
* Verify that there are no files present which do not have a description in `ro-crate-metadata.json`

The validation process MUST report all errors accordingly, else the validation process MUST report that the RO-Crate copy is valid according to the specified manifest details.
