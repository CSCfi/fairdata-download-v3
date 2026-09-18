<?php

ini_set('display_errors', 0);
ini_set('display_startup_errors', 0);
error_reporting(E_ALL);

require_once 'vendor/autoload.php';
require_once 'validate.php';

// Load environment variables from ../settings.cfg if they aren't already set in the environment
$settingsFile = dirname(__DIR__) . '/settings.cfg';
if (file_exists($settingsFile)) {
    $lines = file($settingsFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    foreach ($lines as $line) {
        $line = trim($line);
        // Skip comments and lines without key-value pairs
        if (str_starts_with($line, '#') || !str_contains($line, '=')) {
            continue;
        }
        [$key, $value] = explode('=', $line, 2);
        $key = trim($key);
        // Trim optional quotes around values (e.g. KEY="value")
        $value = trim($value, "\"' \t\n\r\0\x0B");
        // Only set the variable if it isn't already present in system environment, allowing the
        // environment to override the settings.cfg file
        if (getenv($key) === false) {
            putenv("{$key}={$value}");
            $_ENV[$key] = $value;
            $_SERVER[$key] = $value;
        }
    }
}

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

$server->on('propFind', function(\Sabre\DAV\PropFind $propFind, \Sabre\DAV\INode $node) use ($publicWebdavRoot) {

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

    // Construct and publish an event to the Fairdata Web Events API derived from the provided WebDAV PROPFIND
    // request if it corresponds to the dataset subdirectory of a temporary dataset share, i.e. only PROPFIND
    // requests which exactly match the request URL pattern /webdav/{accessId}/{datasetId}[/.*]
    // Note: We maintain a sentinel file to ensure we only report WebDAV access once per day per temporary share.

    try {

        $requestUrl = $_SERVER['REQUEST_URI'] ?? '';
        $reportUrl = '';
        $scope = '';

        if (empty($requestUrl)) {
            throw new Exception("PROPFIND request URL is empty");
        }

        // Extract only the path component in case query parameters exist
        $path = parse_url($requestUrl, PHP_URL_PATH);

        // Split path into segments, ignoring leading and trailing slashes
        $segments = array_values(array_filter(explode('/', $path), 'strlen'));

        // Check if path has EXACTLY 3 segments and starts with 'webdav' (index 0)
        // This limits reported events to only those PROPFIND requests for the root dataset directory within the
        // temporary webdav dataset share, but no other requests
        if (count($segments) === 3 && $segments[0] === 'webdav') {

            $accessId   = $segments[1];
            $datasetId  = $segments[2];
    
            // Resolve path to the dataset share root directory
            $shareDir = $publicWebdavRoot . '/' . $accessId;

            // If the dataset share directory doesn't exist, skip reporting
            if (!is_dir($shareDir)) {
                return;
            }

            // If the hidden .webdav_sessions directory doesn't exist, skip reporting
            $sessionsDir = $shareDir . '/.webdav_sessions';
            if (!is_dir($sessionsDir)) {
                return;
            }

            // Sentinel filename format: {shareDir}/.webdav_sessions/YYYY-MM-DD
            $today = date('Y-m-d');
            $sentinelFile = $sessionsDir . '/' . $today;

            // If today's sentinel already exists for this share, skip reporting (only report once per day)
            if (file_exists($sentinelFile)) {
                return;
            }

            // Create sentinel file to mark daily session logged and prevent race conditions
            if (touch($sentinelFile) !== false) {
                if (!chmod($sentinelFile, 0660)) {
                    throw new Exception(sprintf("ERROR: WebDAV metrics failed to set permissions on sentinel file: %s", $sentinelFile));
                }
            } else {
                throw new Exception(sprintf("ERROR: WebDAV metrics failed to touch sentinel file: %s", $sentinelFile));
            }

            $scope = sprintf("%s / WEBDAV / %s", $datasetId, $accessId);

            error_log(sprintf("INFO: Publishing WebDAV dataset share access event: %s", $scope));

            $reportUrl = sprintf(
                "%s/report?token=%s&environment=%s&service=DOWNLOAD&scope=%s",
                getenv('FDWE_API'),
                getenv('FDWE_TOKEN'),
                getenv('ENVIRONMENT'),
                rawurlencode($scope)
            );

            $ch = curl_init($reportUrl);
            curl_setopt($ch, CURLOPT_POST, true);
            curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
            curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
            curl_setopt($ch, CURLOPT_SSL_VERIFYHOST, false);

            $responseBody = curl_exec($ch);
            $statusCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
            $curlError = curl_error($ch);
            curl_close($ch);

            if ($curlError) {
                throw new Exception($curlError);
            }

            if ($statusCode !== 200) {
                throw new Exception($responseBody);
            }
        }

    } catch (Throwable $error) {
        error_log(sprintf(
            "ERROR: Failed to publish WebDAV dataset share access event: scope = %s: reportUrl = %s: %s",
            $scope ?? '',
            $reportUrl ?? '',
            $error->getMessage()
        ));
    }

}, 200); // Priority 200 ensures it runs after core plugins populate defaults

// Run the SabreDAV server
$server->start();
