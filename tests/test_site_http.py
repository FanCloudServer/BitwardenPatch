import base64, json, os, pathlib, sys, tempfile, unittest, urllib.error
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import site_http


class SiteHttpTests(unittest.TestCase):
    def test_credentials_only_reach_the_configured_site_and_safe_redirects(self):
        with tempfile.TemporaryDirectory() as directory:
            auth = pathlib.Path(directory) / 'auth.json'
            auth.write_text(json.dumps({'site_url': 'https://example.com/bitwarden/',
                                        'username': 'test', 'password': 'test-only-password'}))
            with patch.dict(os.environ, {'BITWARDEN_SITE_AUTH_FILE': str(auth)}):
                request = site_http.request('https://example.com/bitwarden/repo/index-v1.jar')
                expected = 'Basic ' + base64.b64encode(b'test:test-only-password').decode()
                self.assertEqual(request.get_header('Authorization'), expected)
                for url in ('https://evil.example/bitwarden/repo/', 'http://example.com/bitwarden/',
                            'https://example.com/bitwarden-other/', 'https://example.com/bitwarden/../outside'):
                    self.assertIsNone(site_http.request(url).get_header('Authorization'))
                redirect = site_http.ScopedRedirect()
                safe = redirect.redirect_request(request, None, 302, '', {}, 'https://example.com/bitwarden/repo/x')
                self.assertEqual(safe.get_header('Authorization'), expected)
                with self.assertRaisesRegex(urllib.error.URLError, 'outside'):
                    redirect.redirect_request(safe, None, 302, '', {}, 'https://evil.example/bitwarden/')

    def test_unconfigured_requests_keep_working_without_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {'BITWARDEN_SITE_AUTH_FILE': str(pathlib.Path(directory) / 'missing')}):
                self.assertIsNone(site_http.request('https://example.com/bitwarden/').get_header('Authorization'))


if __name__ == '__main__':
    unittest.main()
