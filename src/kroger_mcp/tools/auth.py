"""
Authentication tools module for Kroger MCP server

This module provides OAuth authentication tools designed specifically for MCP context,
where the browser-based authentication flow needs to be handled through user interaction
rather than automated browser opening.
"""
import os
import secrets
from typing import Dict, Any
from fastmcp import Context
from dotenv import load_dotenv
from urllib.parse import urlparse, parse_qs, urlencode

# Import the PKCE utilities from kroger-api
from kroger_api.utils import generate_pkce_parameters
from kroger_api import KrogerAPI
from .shared import invalidate_authenticated_client

# Load environment variables
load_dotenv()

# Store PKCE parameters between steps
_pkce_params = None
_auth_state = None
_auth_client = None

def register_auth_tools(mcp):
    """Register authentication-specific tools with the FastMCP server"""
    
    @mcp.tool()
    async def start_authentication(ctx: Context = None) -> Dict[str, Any]:
        """
        Start the OAuth authentication flow with Kroger.
        
        This tool returns a URL that the user needs to open in their browser
        to authenticate with Kroger. After authorization, the user will be
        redirected to a callback URL that they need to copy and paste back.
        
        Returns:
            Dictionary with authorization URL and instructions
        """
        global _pkce_params, _auth_state, _auth_client
        
        # Get client_id and redirect_uri from environment
        client_id = os.environ.get("KROGER_CLIENT_ID")
        redirect_uri = os.environ.get("KROGER_REDIRECT_URI", "http://localhost:8000/callback")
        
        if not client_id or not os.environ.get("KROGER_CLIENT_SECRET"):
            if ctx:
                await ctx.error("Missing KROGER_CLIENT_ID or KROGER_CLIENT_SECRET environment variable")
            return {
                "error": True,
                "message": "Missing KROGER_CLIENT_ID or KROGER_CLIENT_SECRET environment variable. Please set up your Kroger API credentials."
            }
        
        # Generate PKCE parameters
        _pkce_params = generate_pkce_parameters()

        # Generate a state parameter for CSRF protection
        _auth_state = secrets.token_urlsafe(32)

        # Initialize the Kroger API client
        kroger = KrogerAPI(redirect_uri=redirect_uri)
        
        # Scopes needed for Kroger API (cart.basic:write is needed for cart operations)
        scopes = "product.compact cart.basic:write profile.compact"
        
        # Get the authorization URL with PKCE
        # The SDK concatenates unescaped query values, breaking clickable links.
        auth_url = kroger.client.BASE_URL + "/v1/connect/oauth2/authorize?" + urlencode({
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": scopes,
            "state": _auth_state,
            "code_challenge": _pkce_params["code_challenge"],
            "code_challenge_method": _pkce_params["code_challenge_method"],
        })
        _auth_client = kroger

        if ctx:
            await ctx.info("Generated Kroger authorization link")
        
        return {
            "auth_url": auth_url,
            "instructions": (
                "1. Click this link to authorize: [🔗 Authorize Kroger Access]({auth_url})\n"
                "   - Please present the authorization URL as a clickable markdown link\n"
                "2. Log in to your Kroger account and authorize the application\n"
                "3. After authorization, you'll be redirected to a callback URL\n"
                "4. Copy the FULL redirect URL from your browser's address bar, even if localhost shows a connection error\n"
                "5. Use the complete_authentication tool with that URL to complete the process"
            ).format(auth_url=auth_url)
        }
    
    @mcp.tool()
    async def complete_authentication(redirect_url: str, ctx: Context = None) -> Dict[str, Any]:
        """
        Complete the OAuth flow using the redirect URL from Kroger.
        
        After opening the auth URL in your browser and authorizing the app,
        you'll be redirected to a callback URL. Copy that entire URL and
        pass it to this tool to complete the authentication process.
        
        Args:
            redirect_url: The full URL from your browser after authorization
            
        Returns:
            Dictionary indicating authentication status
        """
        global _pkce_params, _auth_state, _auth_client
        
        if not _pkce_params or not _auth_state or not _auth_client:
            if ctx:
                await ctx.error("Authentication flow not started")
            return {
                "error": True,
                "message": "Authentication flow not started. Please use start_authentication first."
            }
            
        try:
            # Parse the redirect URL
            parsed_url = urlparse(redirect_url)
            query_params = parse_qs(parsed_url.query)
            
            expected = urlparse(_auth_client.client.redirect_uri)
            if (parsed_url.scheme, parsed_url.netloc, parsed_url.path) != (expected.scheme, expected.netloc, expected.path):
                return {"error": True, "message": "Callback address does not match the login request."}
            if query_params.get("state") != [_auth_state]:
                return {"error": True, "message": "State parameter mismatch. Use the callback from the latest start_authentication request."}
            if "error" in query_params:
                _pkce_params = _auth_state = _auth_client = None
                return {"error": True, "message": "Kroger authorization was denied or failed. Please start authentication again."}

            # Extract code and state
            if len(query_params.get('code', [])) != 1:
                if ctx:
                    await ctx.error("Authorization code not found in redirect URL")
                return {
                    "error": True,
                    "message": "Authorization code not found in redirect URL. Please check the URL and try again."
                }
                
            auth_code = query_params['code'][0]
            # Reuse the exact redirect URI and credentials used to start login.
            kroger = _auth_client
            
            # Exchange the authorization code for tokens with the code verifier
            if ctx:
                await ctx.info(f"Exchanging authorization code for tokens with code_verifier")
            
            # Use the code_verifier from the PKCE parameters
            token_info = kroger.authorization.get_token_with_authorization_code(
                auth_code,
                code_verifier=_pkce_params["code_verifier"]
            )
            
            # Clear PKCE parameters and state after successful exchange
            _pkce_params = None
            _auth_state = None
            _auth_client = None
            invalidate_authenticated_client()
            
            if ctx:
                await ctx.info(f"Authentication successful!")
            
            # Return success response
            return {
                "success": True,
                "message": "Authentication successful! You can now use Kroger API tools that require authentication.",
                "token_info": {
                    "expires_in": token_info.get("expires_in"),
                    "token_type": token_info.get("token_type"),
                    "scope": token_info.get("scope"),
                    "has_refresh_token": "refresh_token" in token_info
                }
            }
            
        except Exception:
            error_message = "Could not exchange the authorization code. Start authentication again and use the new callback URL."
            
            if ctx:
                await ctx.error(f"Authentication error: {error_message}")
                
            return {
                "error": True,
                "message": f"Authentication failed: {error_message}"
            }
