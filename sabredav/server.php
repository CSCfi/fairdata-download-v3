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

$authBackend = new ValidateDownloadServiceToken($validationEndpoint, $trustedToken, $realmString);
$authPlugin = new \Sabre\DAV\Auth\Plugin($authBackend);
$server->addPlugin($authPlugin);

// Disable browser plugin
$server->addPlugin(new \Sabre\DAV\Browser\Plugin(false));

// Run the SabreDAV server
$server->start();
