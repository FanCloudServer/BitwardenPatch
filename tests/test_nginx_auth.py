import base64, os, pathlib, shutil, socket, subprocess, sys, tempfile, time, unittest
import urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == 'linux' and os.geteuid() == 0
                     and shutil.which('nginx') and shutil.which('htpasswd'), 'isolated root nginx required')
class NginxAuthTests(unittest.TestCase):
    def test_private_downloads_keep_basic_challenges_and_range_support(self):
        with tempfile.TemporaryDirectory(prefix='bitwarden-auth-test-') as directory:
            root = pathlib.Path(directory)
            files = ['index.html', 'style.css', 'site.js', 'repository.json', 'data/versions.json',
                     'repo/index-v1.jar', 'repo/app.apk', 'browser/chrome.zip', 'source/app-source.tar.gz']
            for name in files:
                path = root / 'www/bitwarden' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture-download')
            password_file = root / 'users'
            subprocess.run(['htpasswd', '-iBcC', '5', str(password_file), 'test'],
                           input='test-only-password\n', text=True, capture_output=True, check=True)
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            snippet = (ROOT / 'deploy/nginx.conf').read_text().replace(
                '/etc/nginx/auth/bitwarden-patch.htpasswd', str(password_file))
            config = root / 'nginx.conf'
            config.write_text(f'''user root;
worker_processes 1;
pid {root}/nginx.pid;
error_log {root}/error.log;
events {{ worker_connections 32; }}
http {{
  access_log off;
  server {{
    listen 127.0.0.1:{port};
    root {root}/www;
    error_page 401 = /__oracle_login;
    location = /__oracle_login {{ return 302 https://example.invalid/login; }}
    {snippet}
    location / {{ return 404; }}
  }}
}}
''')
            process = subprocess.Popen(['nginx', '-p', str(root), '-c', str(config), '-g', 'daemon off;'],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for attempt in range(50):
                    try:
                        with socket.create_connection(('127.0.0.1', port), timeout=.1): break
                    except OSError:
                        if process.poll() is not None:
                            self.fail((root / 'error.log').read_text())
                        time.sleep(.1)
                else:
                    self.fail('Isolated nginx did not start')
                def fetch(path, password=None, method='GET', headers=None):
                    headers = dict(headers or {})
                    if password:
                        headers['Authorization'] = 'Basic ' + base64.b64encode(('test:' + password).encode()).decode()
                    request = urllib.request.Request(f'http://127.0.0.1:{port}' + path, headers=headers, method=method)
                    try:
                        response = urllib.request.urlopen(request, timeout=5)
                    except urllib.error.HTTPError as error:
                        response = error
                    with response:
                        return response.status, response.headers, response.read()
                for name in ['', *files, 'missing.apk']:
                    status, headers, data = fetch('/bitwarden/' + name)
                    self.assertEqual(status, 401, name)
                    self.assertIn('Basic realm="Bitwarden Downloads"', headers['WWW-Authenticate'])
                    self.assertIsNone(headers.get('Location'))
                self.assertEqual(fetch('/bitwarden/repo/app.apk', 'wrong')[0], 401)
                for name in ['', *files]:
                    status, headers, data = fetch('/bitwarden/' + name, 'test-only-password')
                    self.assertEqual(status, 200, name)
                    self.assertEqual(data, b'fixture-download')
                    self.assertIn('private', headers['Cache-Control'])
                status, headers, data = fetch('/bitwarden/repo/app.apk', 'test-only-password',
                                              headers={'Range': 'bytes=0-3'})
                self.assertEqual((status, data), (206, b'fixt'))
                self.assertEqual(fetch('/bitwarden/repo/app.apk', 'test-only-password', 'HEAD')[0], 200)
                self.assertEqual(fetch('/bitwarden/missing.apk', 'test-only-password')[0], 404)
            finally:
                process.terminate()
                process.wait(timeout=10)


if __name__ == '__main__':
    unittest.main()
