
# Configuration

It is expected that the deployment directory is `/usr/local/fd/fairdata-download-v3`.

During the testing and piloting phases, it is expected that v3 of the download service is deployed in parallel with the current download service, in all environments, including production, using the hostname `download-v3.<DOMAIN>` and available via port 443.

Once the new version of the service is taken into use, the old version of the service will be renamed `download-v2.<DOMAIN>` until
those servers are fully ramped down, and the new version of the service renamed `download.<DOMAIN>`.

The existing `download` user and group will be used, the same as for the current download service.

The steps detailed below are intended for manual configuration of the new download service. Automated configuration using ansible will need to achieve the same end results, even if orchestrated differently.

## Apache MUST be configured such that MIME Magic is fully disabled

The new version of the download service will run behind apache, which will provide webdav access to dataset shares.

No special / extra apache modules are required; however, the default apache configuration employs MIME type detection magic to specify the encoding of returned files which breaks the portable webdav access and prevents serving all files agnostically as `application/octet-stream`, which is what we want to do.

The `mime_magic_module` must be removed from `/etc/httpd/conf-modules.d/00-base.conf` !!! THIS IS CRITICAL

## Create a new directory for the service sock with the needed ownership and permissions

    sudo mkdir /run/fairdata-download-v3
    sudo chown download:apache /run/fairdata-download-v3
    sudo chmod ug+rwx,o-rwx /run/fairdata-download-v3

## Create a link for the apache configuration

    sudo ln -s /usr/local/fd/fairdata-download-v3/fairdata-download-v3.httpd.conf /etc/httpd/conf.d/fairdata-download-v3.conf

## Create a link for the service definition

    sudo ln -s /usr/local/fd/fairdata-download-v3/fairdata-download-v3.service /etc/systemd/system/fairdata-download-v3.service

## Install and configure PHP + SabreDAV

C.f. https://sabre.io/dav/install

Install essential PHP components:

    sudo dnf install php-fpm php-cli php-json php-xml php-mbstring php-curl -y

Install SabreDAV:

    mkdir /tmp/sabredav-build
    cd /tmp/sabredav-build
    /usr/local/bin/composer require sabre/dav "~4.6.0"
    cd /var/www
    sudo mv /tmp/sabredav-build ./sabredav

Link download service customized components:

    sudo ln -s /usr/local/fd/fairdata-download-v3/sabredav/server.php /var/www/sabredav/server.php
    sudo ln -s /usr/local/fd/fairdata-download-v3/sabredav/validate.php /var/www/sabredav/validate.php

Fix ownership and permissions:

    sudo chown -R apache:apache /var/www/sabredav
    sudo chmod -R 755 /var/www/sabredav

Open `/etc/httpd/conf.modules.d/00-mpm.conf` and ensure that `mod_mpm_event.so` is enabled (uncommented) and
that `mod_mpm_prefork.so` is disabled (commented out).

Open `/etc/php.ini` and ensure the following settings are defined:

    max_execution_time = 3600

Open `/etc/php-fpm.d/www.conf` and ensure the following settings are defined:

    user = apache
    group = apache

    listen = /run/php-fpm/www.sock
    listen.owner = apache
    listen.group = apache
    listen.mode = 0660

    pm = dynamic
    pm.max_children = 150
    pm.start_servers = 20
    pm.min_spare_servers = 10
    pm.max_spare_servers = 30
    pm.max_requests = 1000

    request_terminate_timeout = 0

    ; Define to agree with Download Service v3 settings.cfg:
    env[DOWNLOAD_CACHE_DIR] = "/mnt/download-cache"
    env[DOWNLOAD_HOST] = "download.fd-dev.csc.fi"
    env[TRUSTED_SERVICE_TOKEN] = "DEFINE_ME"

Enable PHP-FPM service:

    sudo systemctl enable --now php-fpm

## Create Download Service settings.cfg

Create the file `/usr/local/fd/fairdata-download-v3/settings.cfg` based on the template `/usr/local/fd/fairdata-download-v3/templates/settings.cfg` with the appropriate values defined for the environment.

## Create read only mount to IDA storage root

The IDA data storage root must be made accessible to the download service via a read-only mount that utilizes bindfs + fuse on the IDA service side with symlink resolution, to hide all glusterfs/symlink aspects. The bindfs mount should be created on one of the IDA front end servers and shared to the download service over NFS.

It is expected that the read-only mount for the download service will be hosted on ida243.

a. Install and configure fuse3 + bindfs on ida243

    sudo dnf install epel-release
    sudo dnf install fuse3 fuse3-libs
    sudo dnf install bindfs

b. Create the directory on ida243, where the read-only download-ida-storage NFS share will be located

    sudo mkdir /srv/download-ida-storage

c. Use bindfs on ida243 to create a FUSE based read-only mount with symbolic link resolution

    sudo bindfs -o ro,force-user=apache,force-group=apache \
        --perms=a-w \
        --resolve-symlinks \
        /mnt/storage_vol01/ida \
        /srv/download-ida-storage

d. Share the bindfs mounted directory over NFS

Add to `/etc/exports` on ida243 (with appropriate fsid):

    /srv/download-ida-storage download.{ENVIRONMENT}(ro,fsid=DEFINE_ME,no_subtree_check,sync) # shared to download service

e. Mount the directory on the download service instance

Add to `/etc/fstab` on the download service NFS client:

    ida243.{ENVIRONMENT}:/srv/download-ida-storage /mnt/download-ida-storage nfs ro,defaults,_netdev 0 0

The bindfs (FUSE) layer on the IDA host translates all symbolic links to actual files/folders so on the Download Service NFS client end, they appear as actual files/folders not symbolic links; thus the bindfs layer fully hides all local glusterfs functionality.

And all project frozen files linked to within the dataset shares will be garunteed to be read-only, since the glusterfs volumes are not mounted on the download service and the only access the download service has to the IDA storage is read-only.

Ensure the mount is mounted and the IDA content is accessible read-only on the download service instance.

Note: The above configuration does not include the use of TLS for the read-only NFS mount, which should be used in production (at least).

## Configure the download service v3 cache subdirectories

The new version of the download service uses the existing NFS mounted volume `/mnt/download-cache` but has entirely separate subdirectories from the current download service; however, the group for the `/mnt/download-cache` directory tree will be changed to `apache` (which will not affect the current download service but is necessary for the webdav functionality of v3).

    sudo mkdir /mnt/download-cache/dataset-shares
    sudo mkdir /mnt/download-cache/manifests
    sudo mkdir /mnt/download-cache/temporary-share-access-auth
    sudo mkdir /mnt/download-cache/temporary-share-access-webdav

    sudo chown -R download:apache /mnt/download-cache
    sudo chmod -R 750 /mnt/download-cache

Note: Any playbooks for the current download service which affect the group settings of `/mnt/download-cache` should be tweaked to define `apache` as the group rather than `download` so that on subsequent deployments the ownership and permissions are not reset to `download:download` but remain `download:apache`.

## Generate the Python3 environment

    /usr/local/fd/fairdata-download-v3/utils/initialize-venv


## Start the service and run the automated tests to ensure all is well

    systemctl daemon-reload
    systemctl enable fairdata-download-v3
    systemctl start fairdata-download-v3
    /usr/local/fd/fairdata-download-v3/tests/run-tests

## Configure the following cron jobs in /etc/cron.d/fairdata-download-v3

    SHELL=/bin/bash
    PATH=/sbin:/bin:/usr/sbin:/usr/bin
    MAILTO=ida-dev-request@listat.csc.fi

    # Add dataset shares for newly published datasets
    # Run every 5 minutes, but only if not already running
    # Runs at :00, :05, :10, :15, :20, :25, :30, :35, :40, :45, :50, :55
    */5 * * * * download flock -n /tmp/generate-new-dataset-shares.lock /usr/local/fd/fairdata-download-v3/appsupport/generate-new-dataset-shares >/dev/null

    # Flush shares for datasets that are no longer published
    # Run every 5 minutes, with 1 minute offset, but only if not already running
    # Runs at :01, :06, :11, :16, :21, :26, :31, :36, :41, :46, :51, :56
    1-59/5 * * * * download flock -n /tmp/flush-deprecated-dataset-shares.lock /usr/local/fd/fairdata-download-v3/appsupport/flush-deprecated-dataset-shares >/dev/null

    # Revoke temporary dataset share access where tokens have expired or where the dataset share no longer exists
    # Run every 5 minutes, with 2 minute offset, but only if not already running
    # Runs at :02, :07, :12, :17, :22, :27, :32, :37, :42, :47, :52, :57
    2-59/5 * * * * download flock -n /tmp/revoke-expired-temporary-dataset-share-access.lock /usr/local/fd/fairdata-download-v3/appsupport/revoke-expired-temporary-dataset-share-access >/dev/null

    # Update dataset shares for datasets that have changed
    # Run every 5 minutes, with 3 minute offset, but only if not already running
    # Runs at :03, :08, :13, :18, :23, :28, :33, :38, :43, :48, :53, :58
    3-59/5 * * * * download flock -n /tmp/update-dataset-shares.lock /usr/local/fd/fairdata-download-v3/appsupport/update-dataset-shares >/dev/null

    # Perform quick check validation on all dataset shares (no checksums)
    # Run weekly, every Friday at midnight, but only if not already running
    # Any dataset shares still being regenerate or otherwise not availabled will be skipped / ignored
    0 0 * * 5 download flock -n /tmp/validate-all-dataset-shares-quick-check.lock /usr/local/fd/fairdata-download-v3/appsupport/validate-all-dataset-shares --quick-check >/dev/null

    # Perform full checksum validation on all dataset shares
    # Run monthly, on the first day of the month at midnight, but only if not already running
    # Any dataset shares still being regenerated or otherwise not available will be skipped / ignored
    0 0 1 * * download flock -n /tmp/validate-all-dataset-shares-full.lock /usr/local/fd/fairdata-download-v3/appsupport/validate-all-dataset-shares >/dev/null

## Install Powershell in non-production environments

In order to run the automated tests, install powershell:

    curl -sSL https://packages.microsoft.com/config/rhel/9.0/prod.repo | sudo tee /etc/yum.repos.d/microsoft.repo
    sudo dnf makecache && sudo dnf install -y powershell

## Configuring git to ignore files in tests/datasets

There are test datasets managed statically as part of the repository, but their size can cause most git operations to be slow if they are included, so it may be preferred to ignore them. If they ever change, it will be necessary to temporarily revert ignoring them in order to commit the changes, and then re-ignore them.

Ignore:

    git ls-files -z "tests/datasets" | xargs -0 git update-index --assume-unchanged

Revert:

    git ls-files -z "tests/datasets" | xargs -0 git update-index --no-assume-unchanged
