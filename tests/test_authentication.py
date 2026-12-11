import asyncio
import os
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse, urlencode

from kroger_mcp.tools import auth, shared, profile_tools
from kroger_api import KrogerAPI
from kroger_api.token_storage import load_token, save_token


class Registry:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def register(fn):
            self.tools[fn.__name__] = fn
            return fn
        return register


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {
            'KROGER_CLIENT_ID': 'test-client',
            'KROGER_CLIENT_SECRET': 'test-secret',
            'KROGER_TOKEN_DIR': self.temp.name,
        })
        self.env.start()
        os.environ.pop('KROGER_REDIRECT_URI', None)
        auth._pkce_params = auth._auth_state = auth._auth_client = None
        shared.invalidate_authenticated_client()
        self.registry = Registry()
        auth.register_auth_tools(self.registry)
        profile_tools.register_tools(self.registry)

    def tearDown(self):
        shared.invalidate_authenticated_client()
        self.env.stop()
        self.temp.cleanup()

    def call(self, name, **kwargs):
        return asyncio.run(self.registry.tools[name](**kwargs))

    def callback(self, **extra):
        return auth._auth_client.client.redirect_uri + '?' + urlencode({
            'code': 'test-code', 'state': auth._auth_state, **extra})

    def test_link_is_encoded_and_default_redirect_is_used(self):
        result = self.call('start_authentication')
        self.assertNotIn(' ', result['auth_url'])
        query = parse_qs(urlparse(result['auth_url']).query)
        self.assertEqual(query['redirect_uri'], ['http://localhost:8000/callback'])
        self.assertIn('profile.compact', query['scope'][0].split())
        self.assertEqual(query['code_challenge_method'], ['S256'])

    def test_redirect_query_and_special_client_id_are_encoded(self):
        os.environ['KROGER_REDIRECT_URI'] = 'http://localhost:8123/callback?app=x&mode=y'
        os.environ['KROGER_CLIENT_ID'] = 'a+b&c'
        result = self.call('start_authentication')
        query = parse_qs(urlparse(result['auth_url']).query)
        self.assertEqual(query['client_id'], ['a+b&c'])
        self.assertEqual(query['redirect_uri'], [os.environ['KROGER_REDIRECT_URI']])

    def test_missing_secret_returns_actionable_error(self):
        os.environ.pop('KROGER_CLIENT_SECRET')
        self.assertTrue(self.call('start_authentication')['error'])

    def test_bad_state_and_wrong_callback_do_not_exchange(self):
        self.call('start_authentication')
        with patch.object(auth._auth_client.authorization, 'get_token_with_authorization_code') as exchange:
            self.assertTrue(self.call('complete_authentication', redirect_url=self.callback(state='wrong'))['error'])
            self.assertTrue(self.call('complete_authentication', redirect_url=self.callback().replace('/callback', '/other'))['error'])
            exchange.assert_not_called()

    def test_denied_login_is_reported(self):
        self.call('start_authentication')
        result = self.call('complete_authentication', redirect_url=self.callback(error='access_denied'))
        self.assertIn('denied', result['message'])
        self.assertIsNone(auth._auth_client)

    def test_exchange_persists_token_and_replaces_cached_account(self):
        self.call('start_authentication')
        verifier = auth._pkce_params['code_verifier']
        shared._authenticated_client = Mock()
        response = Mock()
        response.json.return_value = {'access_token': 'new-access', 'refresh_token': 'new-refresh'}
        with patch('kroger_api.client.requests.post', return_value=response) as post:
            result = self.call('complete_authentication', redirect_url=self.callback())
        self.assertTrue(result['success'])
        self.assertEqual(post.call_args.kwargs['data']['code_verifier'], verifier)
        self.assertEqual(post.call_args.kwargs['data']['redirect_uri'], 'http://localhost:8000/callback')
        self.assertEqual(load_token('.kroger_token_user.json')['access_token'], 'new-access')
        self.assertIsNone(shared._authenticated_client)
        self.assertIsNone(auth._auth_state)
        self.assertNotIn('new-access', str(result))
        with patch.object(shared.requests, 'get', return_value=Mock(status_code=200)) as get:
            client = shared.get_authenticated_client()
        self.assertEqual(client.client.token_info['access_token'], 'new-access')
        self.assertTrue(get.call_args.args[0].endswith('/v1/identity/profile'))
        self.assertEqual(get.call_args.kwargs['timeout'], 15)

    def test_force_reauthenticate_removes_saved_token(self):
        save_token({'access_token': 'old'}, '.kroger_token_user.json')
        shared._authenticated_client = Mock()
        self.assertTrue(self.call('force_reauthenticate')['success'])
        self.assertIsNone(load_token('.kroger_token_user.json'))
        self.assertIsNone(shared._authenticated_client)

    def test_expired_user_token_refreshes_once(self):
        save_token({'access_token': 'old', 'refresh_token': 'refresh'}, '.kroger_token_user.json')
        response = Mock()
        response.json.return_value = {'access_token': 'new', 'refresh_token': 'rotated'}
        with patch.object(shared.requests, 'get', side_effect=[Mock(status_code=401), Mock(status_code=200)]), patch('kroger_api.client.requests.post', return_value=response) as post:
            client = shared.get_authenticated_client()
        self.assertEqual(post.call_count, 1)
        self.assertEqual(client.client.token_info['access_token'], 'new')

    def test_cli_preserves_configured_redirect(self):
        from kroger_mcp.cli import main
        os.environ['KROGER_REDIRECT_URI'] = 'http://localhost:9876/callback'
        with patch('sys.argv', ['kroger-mcp-cli']), patch('kroger_mcp.server.create_server') as create:
            main()
        self.assertEqual(os.environ['KROGER_REDIRECT_URI'], 'http://localhost:9876/callback')
        create.return_value.run.assert_called_once()

    def test_cli_explicit_redirect_overrides_environment(self):
        from kroger_mcp.cli import main
        os.environ['KROGER_REDIRECT_URI'] = 'http://localhost:9876/callback'
        with patch('sys.argv', ['kroger-mcp-cli', '--redirect-uri', 'http://localhost:9123/callback']), patch('kroger_mcp.server.create_server'):
            main()
        self.assertEqual(os.environ['KROGER_REDIRECT_URI'], 'http://localhost:9123/callback')

    def test_permission_error_does_not_refresh(self):
        save_token({'access_token': 'old', 'refresh_token': 'refresh'}, '.kroger_token_user.json')
        with patch.object(shared.requests, 'get', return_value=Mock(status_code=403)), patch('kroger_api.client.requests.post') as post:
            with self.assertRaisesRegex(RuntimeError, 'Profile permission'):
                shared.get_authenticated_client()
        post.assert_not_called()


if __name__ == '__main__':
    unittest.main()
