<?php

ini_set('display_errors', 0);
ini_set('display_startup_errors', 0);
error_reporting(E_ALL);

require_once 'vendor/autoload.php';
require_once 'validate.php';

$downloadCacheRoot = getenv('DOWNLOAD_CACHE_DIR');
$downloadHost      = getenv('DOWNLOAD_HOST');
$trustedToken      = getenv('TRUSTED_SERVICE_TOKEN');

$publicWebdavRoot = $downloadCacheRoot . '/temporary-share-access-webdav';
$rootDirectory = new \Sabre\DAV\FS\Directory($publicWebdavRoot);

$server = new \Sabre\DAV\Server($rootDirectory);
$server->setBaseUri('/webdav'); 
$validationEndpoint = 'https://' . $downloadHost . '/api/validate';
$realmString = 'Fairdata Download Service WebDAV Share';

// Add authentication plugin
$authBackend = new ValidateDownloadServiceToken($validationEndpoint, $trustedToken, $realmString);
$authPlugin = new \Sabre\DAV\Auth\Plugin($authBackend);
$server->addPlugin($authPlugin);

// Disable browser plugin
$server->addPlugin(new \Sabre\DAV\Browser\Plugin(false));

// Strip all quota and locking properties from PROPFIND responses to prevent MacOS Finder
// background probes resulting in mount delays
$server->on('propFind', function(\Sabre\DAV\PropFind $propFind, \Sabre\DAV\INode $node) {
    if (!($node instanceof \Sabre\DAV\ICollection)) {
        return;
    }

    // Strip all quota properties to prevent macOS Finder background probes
    $propFind->set('{DAV:}quota-used-bytes', null, 404);
    $propFind->set('{DAV:}quota-available-bytes', null, 404);
    $propFind->set('{DAV:}quota-assigned-bytes', null, 404);
    $propFind->set('{DAV:}quotaused', null, 404);
    $propFind->set('{DAV:}quota', null, 404);

    // Strip locking structures
    $propFind->set('{DAV:}supportedlock', null, 404);
    $propFind->set('{DAV:}lockdiscovery', null, 404);
}, 200); // Priority 200 ensures it runs after core plugins populate defaults

// Run the SabreDAV server
$server->start();
