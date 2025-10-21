
1. Install fuse3 and bindfs:

sudo dnf install fuse3 fuse3-libs
sudo dnf install epel-release
sudo dnf install bindfs

Add to /etc/sudoers:
download ALL=(root) NOPASSWD: /bin/bindfs * /mnt/download-cache/dataset-shares/* /mnt/download-cache/temporary-shares/*
download ALL=(root) NOPASSWD: /usr/bin/umount /mnt/download-cache/temporary-shares/*

2. Apache MUST be configured such that MIME Magic is fully disabled:

Remove mime_magic_module from /etc/httpd/conf-modules.d/00-base.conf !!! CRITICAL

3. The following script MUST be run after every reboot!

/usr/local/fd/fairdata-download-v2/appsupport/remount-all-temporary-dataset-shares

4. Configure the following cron jobs:

# Add dataset shares for newly published datasets
# Run every 5 minutes
*/5 * * * * /usr/local/fd/fairdata-download-v2/appsupport/generate-dataset-shares

# Flush shares for datasets that are no longer published
# Run every night at 01:00
0 1 * * * * /usr/local/fd/fairdata-download-v2/appsupport/flush-deprecated-dataset-shares

# Flush temporary dataset shares that have expired
# Run every night at 02:00
0 2 * * * * /usr/local/fd/fairdata-download-v2/appsupport/flush-expired-temporary-dataset-shares

---

5. Create read only mount to IDA storage root

The IDA data storage root must be made accessible to the download service via a read-only mount
that utilizes bindfs + fuse with symlink resolution, to hide all glusterfs/symlink aspects. The
bindfs mount should be created on one of the IDA front end servers and shared to the download
service over NFS.

a. Create a directory on the IDA server where the read-only download-ida-storage NFS share will be located

mkdir /mnt/download-ida-storage

b. Install and configure fuse3 + bindfs

sudo dnf install epel-release
sudo dnf install fuse3 fuse3-libs
sudo dnf install bindfs

c. Use bindfs to create a FUSE based read-only mount with symbolic link resolution

sudo bindfs -o ro,force-user=apache,force-group=apache \
    --perms=a-w \
    --resolve-symlinks \
    /mnt/storage_vol01/ida \
    /mnt/download-ida-storage

d. Share the bindfs mounted directory over NFS

Add to /etc/exports: 

/mnt/download-ida-storage *(ro,fsid=?,no_subtree_check,sync) # shared to download service

The bindfs (FUSE) layer translates all symbolic links to actual files/folders so on the Download Service NFS client
end, they appear as actual files/folders not symbolic links; thus the bindfs layer fully hides all local glusterfs
functionality.

And all project frozen files linked to from dataset shares will be garunteed to be read-only, since the glusterfs
volumes are not mounted on the download service and the only access the download service has is read-only.

