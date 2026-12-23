
# Manifest RO-Crate Profile Specification

The Manifest RO-Crate Profile enables both structural validation and full content integrity validation of an RO-Crate copy, ensuring that it is a bit-perfect representation of the described content such that:

* Every file described in `ro-crate-metadata.json` is present
* Every file present which is described in `ro-crate-metadata.json` matches the manifest characteristics specified in its description in `ro-crate-metadata.json`
* There are no files present which do not have a description in `ro-crate-metadata.json`, unless explicitly excepted herein

## Requirements

Every file included in the RO-Crate MUST have a description in `ro-crate-metadata.json` where the `@type` is `File`, unless explicitly excepted herein.

Every file description MUST define the `contentSize` of the file in bytes as a plain string corresponding to its minimal canonical base-10 non-negative integer form matching the pattern `^(0|[1-9][0-9]*)$`, unless explicitly excepted herein.

Every file description MUST define the `sha256` checksum of the file as a plain string corresponding to the unadorned SHA-256 checksum hash in canonical lowercase hexadecimal form matching the pattern `^[a-f0-9]{64}$`, unless explicitly excepted herein.

An **attached** RO-Crate which conforms to this profile MUST include the special file `ro-crate-metadata.json.sha256` in the root directory of the attached RO-Crate.

An **attached** RO-Crate which conforms to this profile MAY include the special file `ro-crate-metadata.json.sha256.asc` in the root directory of the attached RO-Crate.

### ro-crate-metadata.json

The file `ro-crate-metadata.json` MUST have a description in `ro-crate-metadata.json` where the `@type` is `CreativeWork` as mandated by the RO-Crate specification.

The file `ro-crate-metadata.json` description MUST NOT have any `contentSize`, `sha256`, or other technical file metadata properties defined such that their values are dependent on the serialization or storage characteristics of the `ro-crate-metadata.json` file where the values might change when the file contents or storage state changes.

### ro-crate-metadata.json.sha256

Within an **attached** RO-Crate:

The file `ro-crate-metadata.json.sha256` MUST exist and MUST NOT have a description in `ro-crate-metadata.json`.

The file `ro-crate-metadata.json.sha256` MUST contain exactly and only the checksum of the `ro-crate-metadata.json` file as a plain string corresponding to the unadorned SHA-256 checksum hash in canonical lowercase hexadecimal form matching the pattern `^[a-f0-9]{64}$`.

### ro-crate-metadata.json.sha256.asc

Within an **attached** RO-Crate:

The file `ro-crate-metadata.json.sha256.asc` MAY exist and MUST NOT have a description in `ro-crate-metadata.json`.

The file `ro-crate-metadata.json.sha256.asc`, if present, MUST contain a detached digital signature authenticating the exact byte contents of `ro-crate-metadata.json.sha256` as produced by a cryptographic signing mechanism agreed upon by the publisher and relying parties.

The file `ro-crate-metadata.json.sha256.asc`, if present, MUST be disregarded by the validation process and only used to authenticate the `ro-crate-metadata.json.sha256` file against the signature contained therein.

It is not expected that a `ro-crate-metadata.json.sha256.asc` file would be included as part of any persistently stored attached RO-Crate in most scenarios, but would be obtained separately from a trusted agency associated with the service in which the RO-Crate is stored.

This profile does not mandate a specific signing algorithm, key format, or signature serialization; verifiers MUST rely on out-of-band trust policy and issuer configuration to determine supported signature formats and key validity.

### Validation of RO-Crates against Manifest Details

The full validation process applied to the contents of a copy of an RO-Crate which conforms to this profile MUST:

* Verify that the `ro-crate-metadata.json` file is valid based on the checksum stored in `ro-crate-metadata.json.sha256` (if present)
* Verify that every file of `@type` `File` described in `ro-crate-metadata.json` is present
* Verify that every file present which is described in `ro-crate-metadata.json` matches the `sha256` checksum specified in its description in `ro-crate-metadata.json`
* Verify that there are no files present which do not have a description in `ro-crate-metadata.json`, excluding the files `ro-crate-metadata.json.sha256` and `ro-crate-metadata.json.sha256.asc`

The validation process MUST report all errors accordingly, else the validation process MUST report that the RO-Crate copy is valid according to the specified manifest details.

If no `ro-crate-metadata.json.sha256` file is present, such as when a detached RO-Crate is aggregated separately from external sources as defined in the detached RO-Crate `ro-crate-metadata.json` file, then the validity of the `ro-crate-metadata.json` file can only be verified independently and the trustworthiness of the results of the remaining validation process is dependent on that independent verification.

Full content integrity validation using the specified SHA-256 checksums is the definitive means of verifying the integrity of each individual file.

More efficient validation using only content sizes is also possible with storage platforms that independently provide protection against physical data corruption (bit rot), such as resilient storage systems employing integrity validation and self-healing mechanisms. In such environments, regularly scheduled validation using only content sizes provides an efficient means of verifying RO-Crate completeness and detecting unintended changes to the RO-Crate's file inventory without requiring the potentially substantial I/O and computational overhead associated with reading and calculating checksums for every file, which becomes increasingly expensive as the number of files and content volume increases.

Validation using only content sizes MUST NOT be considered a substitute for full content integrity validation using checksums when operating on storage systems that do not independently provide protection against physical data corruption, or when validating transferred, migrated, or otherwise untrusted copies of an RO-Crate.

## Use of the Manifest Profile vs BagIt

The Manifest RO-Crate Profile offers several improvements over conventional RO-Crate solutions utilizing BagIt:

1 - Minimal impact on RO-Crate organization and complexity

Typically, only the single `ro-crate-metadata.json.sha256` file is introduced into an attached RO-Crate structure, minimizing additional complexity and cognitive load resulting from embedding the RO-Crate contents within a BagIt organization, which may be unintuitive to users and distract from the primary contents of the RO-Crate.

Because the special `ro-crate-metadata.json.sha256` file shares the same `ro-crate-` prefix as all other RO-Crate meta-files, it is more easily disregarded by users only interested in the primary content of the RO-Crate rather than its technical definition and structure.

If the optional `ro-crate-metadata.json.sha256.asc` file is also present, it similarly blends into the grouping of RO-Crate meta-files and introduces minimal additional cognitive load.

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

BagIt does not prescribe a single root file to sign, and nesting RO-Crate inside or alongside BagIt creates multiple candidate files rather than one unambiguous anchor. In RO-Crates conforming to the Manifest Profile, a digital signature, when used, MUST be applied to the single, compact `ro-crate-metadata.json.sha256` file, e.g.

    gpg --detach-sign --armor --output ro-crate-metadata.json.sha256.asc ro-crate-metadata.json.sha256

This provides a clear and robust chain of trust with consistent starting point for the entire validation process:

a. Verify the digital signature `ro-crate-metadata.json.sha256.asc` of the `ro-crate-metadata.json.sha256` file

b. Verify that the checksum contained in `ro-crate-metadata.json.sha256` matches that of the `ro-crate-metadata.json` file

c. Use the authenticated and validated `ro-crate-metadata.json` file to validate the remainder of the RO-Crate copy

Because the `ro-crate-metadata.json` file contains the exhaustive file inventory and the checksums of all other files, signing the single, small `ro-crate-metadata.json.sha256` file effectively authenticates the complete manifest, and through validation the entire RO-Crate copy, providing the following practical benefits:

* Minimal signing overhead, irrespective of content size
* A single, unambiguous object to sign and authenticate
* Simplified signature validation and management
* No need to sign individual content files or multiple manifest files
* Independence from the underlying storage or transfer mechanism

Digital signing is of course optional, allowing use of the Manifest Profile whether or not cryptographic authentication is required.

4 - Applicability to detached RO-Crates

In the case of local copies of detached RO-Crates which conform to the Manifest Profile, which are aggregated from their specified external locations, the provided manifest details can be used to fully validate the contents of the aggregated copy, insofar as the detached RO-Crate metadata is deemed to be trustworthy. Such use cases are entirely unaddressed by solutions employing BagIt, which only apply to attached RO-Crates.

In summary, the Manifest RO-Crate Profile and BagIt serve complementary but distinct roles across the lifecycle of a digital object.

BagIt is most effective as a *transient packaging and transfer mechanism* for moving arbitrary digital payloads reliably across systems and storage boundaries. In that role, the bag is a temporary transport envelope created for delivery or staging, verified upon receipt, and not treated as part of the persistent entity itself.

By contrast, the manifest metadata defined by this profile (`contentSize` and `sha256`) is an *intrinsic facet of the persistent entity*. Regardless of how an RO-Crate conforming to the Manifest Profile is transferred, replicated, staged, or stored, its self-describing integrity metadata travels with it as part of the RO-Crate's own representation rather than as an external wrapper.

Embedding a BagIt structure inside an RO-Crate in order to achieve the same integrity validation goals introduces unnecessary structural complexity, transfer-boundary ambiguity, and cognitive load for users trying to understand the persistent entity itself.

Finally, utilization of the Manifest Profile does not prevent existing toolchains from continuing to use BagIt for RO-Crate-agnostic interchange and validation of digital payloads — keeping transport concerns cleanly decoupled from the canonical published representation.
