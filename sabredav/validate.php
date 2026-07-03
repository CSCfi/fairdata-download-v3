<?php

use Sabre\DAV\Auth\Backend\AbstractBasic;
use Sabre\HTTP\RequestInterface;
use Sabre\HTTP\ResponseInterface;

class ValidateDownloadServiceToken extends AbstractBasic {

    private $validationUrl;
    private $bearerToken;
    protected $realm;

    public function __construct(string $validationUrl, string $bearerToken, string $realm) {
        $this->validationUrl = $validationUrl;
        $this->bearerToken = $bearerToken;
        $this->realm = $realm;
    }

    /**
     * Overrides the default getter to return your custom realm string
     */
    public function getRealm(): string {
        return $this->realm;
    }

    /**
     * Authenticates the user based on Basic Auth credentials
     */
    protected function validateUserPass($username, $password): bool {
        if (empty($username) || empty($password)) {
            return false;
        }
        return $this->validateToken($username, $password);
    }

    /**
     * Enforces path-sandboxing logic and handles multi-stage WebDAV structural checks
     */
    public function check(RequestInterface $request, ResponseInterface $response): array {

        // First execute the standard basic auth evaluation first (triggers validateUserPass -> cURL)
        $authInfo = parent::check($request, $response);
        if (!$authInfo[0]) {
            return [false, 'Authentication failed'];
        }

        // Get access_id from the basic auth username
        $principalUri = $authInfo[1];
        $access_id = basename($principalUri);

        // Extract and normalize the request URL path
        $pathInfo = trim($request->getPath(), '/');
        
        // Extract first path segment of request URL
        $pathParts = array_values(array_filter(explode('/', $pathInfo)));
        $firstSegment = !empty($pathParts[0]) ? $pathParts[0] : '';

        // If the first segment is empty, they are trying to access the root /webdav directory, so deny 
        if ($firstSegment === '') {
            return [false, 'Authentication failed'];
        }

        // Deny access if the first path segment does not match the access_id
        if ($firstSegment !== $access_id) {
            return [false, 'Authentication failed'];
        }

        return [true, $access_id];
    }

    /**
     * Executes an HTTP POST request to the Download Service restricted /api/validate endpoint
     */
    private function validateToken(string $access_id, string $access_token): bool {
        $ch = curl_init($this->validationUrl);
        $payload = json_encode(['access_id' => $access_id, 'access_token' => $access_token]);
        
        $headers = [
            'Content-Type: application/json',
            'Authorization: Bearer ' . $this->bearerToken
        ];
        
        curl_setopt($ch, CURLOPT_CUSTOMREQUEST, "POST");
        curl_setopt($ch, CURLOPT_POSTFIELDS, $payload);
        curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 3); // Guard process runtime pool
        
        curl_exec($ch);
        $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        return ($httpCode === 200);
    }
}
