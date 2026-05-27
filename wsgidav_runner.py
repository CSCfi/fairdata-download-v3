import os
import sys

from wsgidav.wsgidav_app import WsgiDAVApp
from wsgidav.dc.base_dc import BaseDomainController

#  THE FIX: Import the explicit filesystem tracking driver provider
from wsgidav.fs_dav_provider import FilesystemProvider

# Ensure the repository root is explicitly in the system path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Import the token verification functions from your true submodule path
from download.core import validate_temporary_dataset_share_token, get_required_env_var

class FairdataTokenDomainController(BaseDomainController):
    """
    Dynamically validates incoming WebDAV connection tokens against our core logic.
    Inherits from BaseDomainController and satisfies all abstract interface hooks.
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
        try:
            validate_temporary_dataset_share_token(user_name, password)
            return True  # Token is alive and valid! Permit entry.
        except Exception:
            return False  # Invalid/Expired token context, drop connection.

# Pull root configuration paths directly from your environment variables
download_cache_root = os.environ.get("DOWNLOAD_CACHE_DIR", "/mnt/download-cache")
temporary_shares_path = os.path.join(download_cache_root, "temporary-shares")

config = {
    "host": "127.0.0.1",
    "port": 8080,
    "provider_mapping": {
        "/webdav": {
            "root": temporary_shares_path,
            "readonly": True,
        }
    },
    "fs_dav_provider": {
        "follow_symlinks": True, # Critical, why we are using WsgiDAV
    },
    "http_authenticator": {
        "domain_controller": FairdataTokenDomainController,
        "accept_basic": True,
        "accept_digest": False, 
        "default_to_digest": False, 
    },
    "simple_dc": {"enable": False}, 
    "property_manager": True, # Required to handle deep structural PROPFIND inquiries smoothly
    "verbose": 1,
}

app = WsgiDAVApp(config)
