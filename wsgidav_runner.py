import os
import sys
from wsgidav.wsgidav_app import WsgiDAVApp
from wsgidav.dc.base_dc import BaseDomainController
from wsgidav.dav_error import DAVError, HTTP_UNAUTHORIZED

# Ensure the repository root is explicitly in the system path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from download.core import validate_temporary_dataset_share_access_token, get_required_env_var

class FairdataTokenDomainController(BaseDomainController):
    """
    Dynamically validates incoming WebDAV connection tokens against our core logic.
    """
    def __init__(self, wsgidav_app, config):
        super().__init__(wsgidav_app, config)

    def get_domain_realm(self, path_info, environ):
        return "Fairdata WebDAV Share"

    def require_authentication(self, realm, environ):
        return True

    def is_authenticated(self, environ):
        return False

    def supports_http_digest_auth(self):
        return False

    def basic_auth_user(self, realm, user_name, password, environ):
        if not user_name or not password:
            return False

        try:
            # 1. Core token verification
            validate_temporary_dataset_share_access_token(user_name, password)
            
            # 2. PATH SANDBOXING
            path_info = environ.get("PATH_INFO", "").strip("/")
            requested_access_id = path_info.split("/")[0] if path_info else ""
            
            if requested_access_id and user_name != requested_access_id:
                print(f"SECURITY ALERT: User '{user_name}' blocked from path '{requested_access_id}'")
                return False 
                
            return True
        except Exception:
            return False

    # 🔐 THE ULTIMATE MAC FIX: Force an explicit HTTP 401 challenge
    def check_access(self, path_info, environ):
        """
        Invoked by WsgiDAV before parsing any folder pathways.
        If the request is anonymous, raise a hard 401 exception to force a login prompt.
        """
        if "HTTP_AUTHORIZATION" not in environ:
            # Raising HTTP_AUTHORIZATION forces the WsgiDAV engine to issue a clean
            # WWW-Authenticate Basic header challenge back to the Mac kernel.
            raise DAVError(HTTP_UNAUTHORIZED)
        return True

# Pull environment paths safely
download_cache_root = os.environ.get("DOWNLOAD_CACHE_DIR", "/mnt/download-cache")
temporary_share_access_webdav_root = os.path.join(download_cache_root, "temporary-share-access-webdav")

config = {
    "host": "127.0.0.1",
    "port": 8080,
    "provider_mapping": {
        "/webdav": {
            "root": temporary_share_access_webdav_root,
            "readonly": True
        }
    },
    "fs_dav_provider": {
        "follow_symlinks": True,
        # Prevent WsgiDAV from computing expensive live properties (like content type or 
        # deep resource stats) during mass directory listings.
        "mutable_live_properties": False
    },
    "http_authenticator": {
        "domain_controller": FairdataTokenDomainController,
        "accept_basic": True,
        "accept_digest": False, 
        "default_to_digest": False
    },
    "ignore_dav_request": [
        r"/\._.*",                  # macOS resource forks
        r"/\.DS_Store",             # Finder layout settings
        r"/\.Trashes",              # Trash folder probes
        r"/\.Spotlight-V100",       # Spotlight indexing probes
        r"/\.metadata_never_index"
    ],
    "simple_dc": {"enable": False}, 
    "property_manager": False,
    "verbose": 1,
}

app = WsgiDAVApp(config)
