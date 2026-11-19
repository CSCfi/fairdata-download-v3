<!-- markdownlint-disable MD041 -->

The following is the proposed fairdata.fi wiki page documenting the public pilot, linked to from Etsin and also provided in invitations to opt-in to the official production pilot.

----

# Fairdata Download Service v3 — Public Pilot

The new version of the Fairdata Download Service introduces more dynamic, scalable, and resource efficient methods for accessing dataset content, based on WebDAV, which provide immediate access to all available datasets of any size without the need to first request the generation of download packages and wait for generation to complete. Complete and partial dataset download as zip archives, and individual dataset file download, are still available; however, zip download options are limited to smaller datasets and dataset content folders, and for larger datasets and folders, the new WebDAV methods should be used.

The new Fairdata Download Service supports mounting datasets read-only in your local filesystem, alleviating the need to first download the dataset before accessing the dataset content, and also supports using tools such as **rclone** for efficient download and easy resumption of interupted downloads, providing ready copy-paste commands for such operations.

See the new [Fairdata Dataset Download Guide](https://download-v3.fairdata.fi/guide/Dataset_Download_Guide_en.html) for details.

## New dataset package structure

The new Fairdata Download Service introduces a new uniform dataset package structure, organized as a
[Research Object Crate (RO-Crate)](https://download-v3.fairdata.fi/guide/Dataset_Package_Guide_en.html#ro-crate)
which bundles the dataset content together with rich metadata, essential documentation and other non-dataset
resources facilitating distribution and consumption of the dataset content, including utilities for validating
downloaded dataset content at any time to verify that the use-copy of the dataset remains valid.

See the new [Fairdata Dataset Package Guide](https://download-v3.fairdata.fi/guide/Dataset_Package_Guide_en.html) for details.

## Activating use of the new Fairdata Download Service

To opt-in to the public pilot and use the new version of the service, click on the following link:

[https://etsin.fairdata.fi?use_download_service_v3=true](https://etsin.fairdata.fi?use_download_service_v3=true)

After having opted-in to the pilot, whenever you request to access a dataset, Etsin will use the new version of the Fairdata Download Service.

## Deactivating use of the new Fairdata Download Service

If at any time you wish to opt-out of the public pilot and return to using the old version of the service, click on the following link:

[https://etsin.fairdata.fi?use_download_service_v3=false](https://etsin.fairdata.fi?use_download_service_v3=false)
