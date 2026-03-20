
It is expected that the deployment directory is `/usr/local/fd/fairdata-download-v2`.

During the testing and piloting phases, it is expected that v2 of the download service is deployed in parallel with the current download service, in all environments, including production, and available via port 4321.

The existing `download` user and group will be used, the same as for the current download service.

The steps detailed below are intended for manual configuration of the new download service. Automated configuration using ansible will need to achieve the same end results, even if orchestrated differently.

### Install fuse3 and bindfs:

    sudo dnf install fuse3 fuse3-libs
    sudo dnf install epel-release
    sudo dnf install bindfs

### Grant permissions to download user to manage bindfs mounts

Add to `/etc/sudoers`:

    download ALL=(root) NOPASSWD: /bin/bindfs * /mnt/download-cache/dataset-shares/* /mnt/download-cache/temporary-shares/*
    download ALL=(root) NOPASSWD: /usr/bin/umount * /mnt/download-cache/temporary-shares/*

### Apache MUST be configured such that MIME Magic is fully disabled

The new version of the download service will run behind apache, which will provide webdav access to dataset shares.

No special / extra apache modules are required; however, the default apache configuration employs MIME type detection magic to specify the encoding of returned files which breaks the portable webdav access and prevents serving all files agnostically as `application/octet-stream`, which is what we want to do.

The `mime_magic_module` must be removed from `/etc/httpd/conf-modules.d/00-base.conf` !!! THIS IS CRITICAL

### Create a new directory for the service sock with the needed ownership and permissions

    sudo mkdir /run/fairdata-download-v2
    sudo chown download:apache /run/fairdata-download-v2
    sudo chmod ug+rwx,o-rwx /run/fairdata-download-v2

### Create a link for the apache configuration

    sudo ln -s /usr/local/fd/fairdata-download-v2/fairdata-download-v2.httpd.conf /etc/httpd/conf.d/fairdata-download-v2.conf

### Create a link for the service definition

    sudo ln -s /usr/local/fd/fairdata-download-v2/fairdata-download-v2.service /etc/systemd/system/fairdata-download-v2.service

### Create settings.cfg

Create the file `/usr/local/fd/fairdata-download-v2/settings.cfg` based on the template `/usr/local/fd/fairdata-download-v2/templates/settings.cfg` with the appropriate values defined for the environment.

### Create read only mount to IDA storage root

The IDA data storage root must be made accessible to the download service via a read-only mount that utilizes bindfs + fuse with symlink resolution, to hide all glusterfs/symlink aspects. The bindfs mount should be created on one of the IDA front end servers and shared to the download service over NFS.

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

### Configure the download service v2 cache subdirectories

The new version of the download service uses the existing NFS mounted volume `/mnt/download-cache` but has entirely separate subdirectories from the current download service; however, the group for the `/mnt/download-cache` directory tree will be changed to `apache` (which will not affect the current download service but is necessary for the webdav functionality of v2).

    sudo mkdir /mnt/download-cache/dataset-shares
    sudo mkdir /mnt/download-cache/temporary-shares
    sudo mkdir /mnt/download-cache/temporary-shares-auth

    sudo chown -R download:apache /mnt/download-cache
    sudo chmod -R ug+rwx,o-rwx /mnt/download-cache

Note: Any playbooks for the current download service which affect the group settings of `/mnt/download-cache` should be tweaked to define `apache` as the group rather than `download` so that on subsequent deployments the ownership and permissions are not reset to `download:download` but remain `download:apache`.

### Generate the Python3 environment

    /usr/local/fd/fairdata-download-v2/utils/initialize-venv

### Start the service and run the automated tests to ensure all is well

    systemctl daemon-reload
    systemctl enable fairdata-download-v2
    systemctl start fairdata-download-v2
    /usr/local/fd/fairdata-download-v2/tests/run-tests

### Configure the following cron jobs

    # Add dataset shares for newly published datasets
    # Run every 5 minutes
    */5 * * * * /usr/local/fd/fairdata-download-v2/appsupport/generate-dataset-shares

    # Flush shares for datasets that are no longer published
    # Run every night at 01:00
    0 1 * * * * /usr/local/fd/fairdata-download-v2/appsupport/flush-deprecated-dataset-shares

    # Flush temporary dataset shares that have expired or where dataset share no longer exists
    # Run every night at 02:00
    0 2 * * * * /usr/local/fd/fairdata-download-v2/appsupport/flush-expired-temporary-dataset-shares

### The following script MUST be run after every reboot!

The following script must be run every time the download service instance is rebooted, after the download service is restarted and fully operational.

The script re-mounts all of the dynamically managed read-only bindfs mounts corresponding to the per-user temporary dataset shares which enable dataset access via webdav as well as download via the API:

    /usr/local/fd/fairdata-download-v2/appsupport/remount-all-temporary-dataset-shares

Note that the temporary dataset shares are dynamically managed by v2 of the download service, so we do not define any of them in the system configuration to be remounted automatically after boot.

The remount utility script can be safely run at any time if any users experience problems accessing a particular temporary share, but the script always must be run after a system reboot.

### Configuring git to ignore files in tests/datasets

There are currently large test datasets managed statically as part of the repository, but their size causes most git operations to be slow if it is included, so it is good to ignore them. If they ever change, it will be necessary to temporarily revert ignoring them in order to commit the changes, and then re-ignore them.

Ignore:

    git ls-files -z "tests/datasets" | xargs -0 git update-index --assume-unchanged

Revert:

    git ls-files -z "tests/datasets" | xargs -0 git update-index --no-assume-unchanged
