"""Read the private download site without exposing its credentials to other URLs."""
import base64, json, os, pathlib, posixpath, urllib.error, urllib.parse, urllib.request

DEFAULT_AUTH = '/etc/bitwarden-patch-build/download-auth.json'


def in_scope(url, base):
    target, scope = urllib.parse.urlsplit(url), urllib.parse.urlsplit(base)
    origin = lambda value: (value.scheme, value.hostname, value.port or (443 if value.scheme == 'https' else 80))
    prefix = posixpath.normpath(urllib.parse.unquote(scope.path)).rstrip('/')
    path = posixpath.normpath(urllib.parse.unquote(target.path))
    return (not target.username and not target.password and origin(target) == origin(scope)
            and (path == prefix or path.startswith(prefix + '/')))


def request(url):
    result = urllib.request.Request(url, headers={'User-Agent': 'bitwarden-patch-build/1'})
    path = pathlib.Path(os.environ.get('BITWARDEN_SITE_AUTH_FILE', DEFAULT_AUTH))
    if path.is_file():
        config = json.loads(path.read_text())
        if in_scope(url, config['site_url']):
            encoded = base64.b64encode((config['username'] + ':' + config['password']).encode()).decode()
            result.add_header('Authorization', 'Basic ' + encoded)
            result.bitwarden_scope = config['site_url']
    return result


class ScopedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        scope = getattr(req, 'bitwarden_scope', None)
        if scope and not in_scope(newurl, scope):
            raise urllib.error.URLError('Refusing authenticated redirect outside the download site')
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and scope:
            redirected.bitwarden_scope = scope
        return redirected


def open_url(url, timeout=60):
    return urllib.request.build_opener(ScopedRedirect()).open(request(url), timeout=timeout)
