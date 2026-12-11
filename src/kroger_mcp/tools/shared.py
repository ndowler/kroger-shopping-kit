"""
Shared utilities and client management for Kroger MCP server
"""

import os
import sys
import json
import requests
from typing import Optional, Dict, Any
from dotenv import load_dotenv

from kroger_api.kroger_api import KrogerAPI
from kroger_api.utils.env import load_and_validate_env, get_zip_code
from kroger_api.token_storage import load_token, get_token_file_path

# Load environment variables
load_dotenv()

# Global state for clients and preferred location
_authenticated_client: Optional[KrogerAPI] = None
_client_credentials_client: Optional[KrogerAPI] = None

# JSON files for configuration storage
PREFERENCES_FILE = "kroger_preferences.json"


def get_client_credentials_client() -> KrogerAPI:
    """Get or create a client credentials authenticated client for public data"""
    global _client_credentials_client
    
    if _client_credentials_client is not None and _client_credentials_client.test_current_token():
        return _client_credentials_client
    
    _client_credentials_client = None
    
    try:
        load_and_validate_env(["KROGER_CLIENT_ID", "KROGER_CLIENT_SECRET"])
        _client_credentials_client = KrogerAPI()
        
        # Try to load existing token first
        token_file = ".kroger_token_client_product.compact.json"
        token_info = load_token(token_file)
        
        if token_info:
            # Test if the token is still valid
            _client_credentials_client.client.token_info = token_info
            if _client_credentials_client.test_current_token():
                # Token is valid, use it
                return _client_credentials_client
        
        # Token is invalid or not found, get a new one
        token_info = _client_credentials_client.authorization.get_token_with_client_credentials("product.compact")
        return _client_credentials_client
    except Exception as e:
        raise Exception(f"Failed to get client credentials: {str(e)}")


def test_user_token(kroger: KrogerAPI) -> bool:
    """Validate on the Identity endpoint, without the SDK's implicit refresh."""
    token = kroger.client.token_info or {}
    if not token.get("access_token"):
        return False
    response = requests.get(
        kroger.client.BASE_URL + "/v1/identity/profile",
        headers={"Authorization": "Bearer " + token["access_token"], "Accept": "application/json"},
        timeout=15,
    )
    if response.status_code == 401:
        return False
    if response.status_code == 403:
        raise RuntimeError("Profile permission is missing. Use start_authentication to sign in again.")
    response.raise_for_status()
    return True


def get_authenticated_client() -> KrogerAPI:
    """Load the user token and refresh only when Kroger rejects it as expired."""
    global _authenticated_client
    load_and_validate_env(["KROGER_CLIENT_ID", "KROGER_CLIENT_SECRET"])
    candidate = _authenticated_client
    if candidate is None:
        token_info = load_token(".kroger_token_user.json")
        if token_info:
            candidate = KrogerAPI(redirect_uri=os.environ.get(
                "KROGER_REDIRECT_URI", "http://localhost:8000/callback"))
            candidate.client.token_info = token_info
            candidate.client.token_file = ".kroger_token_user.json"
    if candidate is not None:
        if test_user_token(candidate):
            _authenticated_client = candidate
            return candidate
        refresh_token = candidate.client.token_info.get("refresh_token")
        if refresh_token:
            try:
                candidate.authorization.refresh_token(refresh_token)
            except requests.HTTPError as exc:
                if exc.response is None or exc.response.status_code not in (400, 401):
                    raise
            else:
                if test_user_token(candidate):
                    _authenticated_client = candidate
                    return candidate
    _authenticated_client = None
    raise RuntimeError(
        "Authentication required. Use start_authentication, then pass the full callback "
        "URL to complete_authentication."
    )


def invalidate_authenticated_client():
    """Invalidate the authenticated client to force re-authentication"""
    global _authenticated_client
    _authenticated_client = None


def invalidate_client_credentials_client():
    """Invalidate the client credentials client to force re-authentication"""
    global _client_credentials_client
    _client_credentials_client = None


def resolve_data_file(filename: str) -> str:
    """Resolve a state file to the shared per-user data directory.

    State files live alongside the OAuth tokens (see
    kroger_api.token_storage.get_token_file_path), NOT the current working
    directory: MCP hosts like Claude Desktop launch the server with a CWD
    that may be read-only and that varies between sessions, which made
    state silently fail to persist (issue #15). Any legacy copy found in
    the CWD is migrated once.
    """
    path = get_token_file_path(filename)
    if not os.path.exists(path) and os.path.exists(filename):
        try:
            with open(filename, 'r') as src, open(path, 'w') as dst:
                dst.write(src.read())
        except Exception as e:
            print(f"Warning: Could not migrate {filename} from CWD: {e}", file=sys.stderr)
    return path


def _load_preferences() -> dict:
    """Load preferences from file"""
    try:
        prefs_path = resolve_data_file(PREFERENCES_FILE)
        if os.path.exists(prefs_path):
            with open(prefs_path, 'r') as f:
                return json.load(f)
    except Exception as e:
        print(f"Warning: Could not load preferences: {e}", file=sys.stderr)
    return {"preferred_location_id": None}


def _save_preferences(preferences: dict) -> None:
    """Save preferences to file"""
    try:
        with open(resolve_data_file(PREFERENCES_FILE), 'w') as f:
            json.dump(preferences, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not save preferences: {e}", file=sys.stderr)


def get_preferred_location_id() -> Optional[str]:
    """Get the current preferred location ID from preferences file"""
    preferences = _load_preferences()
    return preferences.get("preferred_location_id")


def set_preferred_location_id(location_id: str) -> None:
    """Set the preferred location ID in preferences file"""
    preferences = _load_preferences()
    preferences["preferred_location_id"] = location_id
    _save_preferences(preferences)


def format_currency(value: Optional[float]) -> str:
    """Format a value as currency"""
    if value is None:
        return "N/A"
    return f"${value:.2f}"


def get_default_zip_code() -> str:
    """Get the default zip code from environment or fallback"""
    return get_zip_code(default="10001")
