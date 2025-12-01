
### Install fuse3 and bindfs:

    sudo dnf install fuse3 fuse3-libs
    sudo dnf install epel-release
    sudo dnf install bindfs

### Add to /etc/sudoers:

    download ALL=(root) NOPASSWD: /bin/bindfs * /mnt/download-cache/dataset-shares/* /mnt/download-cache/temporary-shares/*
    download ALL=(root) NOPASSWD: /usr/bin/umount /mnt/download-cache/temporary-shares/*

### Apache MUST be configured such that MIME Magic is fully disabled:

Remove mime_magic_module from /etc/httpd/conf-modules.d/00-base.conf !!! CRITICAL

### Create a new directory for the service sock with the needed ownership and permissions

    sudo mkdir /run/fairdata-download-v2
    sudo chown download:apache /run/fairdata-download-v2
    sudo chmod ug+rwx,o-rwx /run/fairdata-download-v2

### Create a link for the apache configuration

    sudo ln -s /usr/local/fd/fairdata-download-v2/fairdata-download-v2.httpd.conf /etc/httpd/conf.d/fairdata-download-v2.conf

### Create a link for the service definition

    sudo ln -s /usr/local/fd/fairdata-download-v2/fairdata-download-v2.service /etc/systemd/system/fairdata-download-v2.service

### Create read only mount to IDA storage root

The IDA data storage root must be made accessible to the download service via a read-only mount that utilizes bindfs + fuse with symlink resolution, to hide all glusterfs/symlink aspects. The bindfs mount should be created on one of the IDA front end servers and shared to the download service over NFS.

a. Create a directory on an IDA server, e.g. ida241, where the read-only download-ida-storage NFS share will be located

    mkdir /srv/download-ida-storage

b. Install and configure fuse3 + bindfs

    sudo dnf install epel-release
    sudo dnf install fuse3 fuse3-libs
    sudo dnf install bindfs

c. Use bindfs to create a FUSE based read-only mount with symbolic link resolution

    sudo bindfs -o ro,force-user=apache,force-group=apache \
        --perms=a-w \
        --resolve-symlinks \
        /mnt/storage_vol01/ida \
        /srv/download-ida-storage

d. Share the bindfs mounted directory over NFS

Add to /etc/exports on the IDA NFS host: 

    /srv/download-ida-storage download.{ENVIRONMENT}(ro,fsid=?,no_subtree_check,sync) # shared to download service

Add to /etc/fstab on the download service NFS client:

    ida241.{ENVIRONMENT}:/srv/download-ida-storage /mnt/download-ida-storage nfs ro,defaults,_netdev 0 0

The bindfs (FUSE) layer on the IDA host translates all symbolic links to actual files/folders so on the Download Service NFS client end, they appear as actual files/folders not symbolic links; thus the bindfs layer fully hides all local glusterfs functionality.

And all project frozen files linked to from dataset shares will be garunteed to be read-only, since the glusterfs volumes are not mounted on the download service and the only access the download service has is read-only.

### Create read only mount to PAS project Data

Similarly to the read only mount to the IDA storage root for the download service, for sharing specific project data to PAS, a directory is created on one of the IDA servers, which will contain symbolic links to the PSO user files/ subdirectories for the projects to be shared.

Note, because PAS needs access to both staging and frozen areas for a project, to pre-validate even non-frozen data, PAS will access files read-only directly from IDA rather than via the download service, via the special directory of project links. PAS will not interact with the download service at all once the read-only NFS mount is operational.

a. Create a directory on an IDA server, e.g. ida241, where links to the relevant project folders will be managed:

    mkdir /var/pas-projects

E.g. given a project 12345 that is on IDA glusterfs volume 3:

    /var/pas-projects/12345 -> /mnt/storage_vol03/ida/PSO_12345/files

b. Use bindfs to create a FUSE based read-only mount with symbolic link resolution

    sudo bindfs -o ro,force-user=apache,force-group=apache \
        --perms=a-w \
        --resolve-symlinks \
        /var/pas-projects \
        /srv/pas-ida-storage

c. Share the bindfs mounted directory over NFS

Add to /etc/exports on the IDA NFS host: 

    /srv/pas-ida-storage {PAS_CLIENT_FQDN}(ro,fsid=?,no_subtree_check,sync) # shared to PAS service

Add to /etc/fstab on the PAS NFS client:

    ida241.{ENVIRONMENT}:/srv/pas-ida-storage /mnt/pas-ida-storage nfs ro,defaults,_netdev 0 0

The PAS client will then be able to access all project files read-only for the projects which are linked and exposed explicitly, and symbolic links will be invisible to the PAS NFS client.


### Ensure the download cache volume is mounted and has correct ownership and permissions

    sudo chown -R download:apache /mnt/download-cache
    sudo chmod -R ug+rwx,o-rwx /mnt/download-cache

### Configure the following cron jobs:

    # Add dataset shares for newly published datasets
    # Run every 5 minutes
    */5 * * * * /usr/local/fd/fairdata-download-v2/appsupport/generate-dataset-shares
    
    # Flush shares for datasets that are no longer published
    # Run every night at 01:00
    0 1 * * * * /usr/local/fd/fairdata-download-v2/appsupport/flush-deprecated-dataset-shares
    
    # Flush temporary dataset shares that have expired
    # Run every night at 02:00
    0 2 * * * * /usr/local/fd/fairdata-download-v2/appsupport/flush-expired-temporary-dataset-shares

### The following script MUST be run after every reboot!

    /usr/local/fd/fairdata-download-v2/appsupport/remount-all-temporary-dataset-shares



### Configuring git to ignore files in tests/datasets for status/diff/etc. operations:

Ignore:

    git ls-files -z "tests/datasets" | xargs -0 git update-index --assume-unchanged

Revert:

    git ls-files -z "tests/datasets" | xargs -0 git update-index --no-assume-unchanged
