import urllib.request
import urllib.error


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = urllib.request.build_opener(NoRedirect())
urls = [
    "/", "/docs", "/docs/", "/docs/index.html",
    "/docs/installation", "/docs/installation/", "/docs/installation/index.html",
    "/articles/", "/articles/index.html",
    "/files/", "/files/index.html",
    "/releases/", "/museum/", "/about/", "/arcade/",
    "/feed.xml", "/atom.xml", "/sitemap.xml", "/robots.txt",
    "/hub/catx.css", "/hub/files-manifest.json",
]
for u in urls:
    req = urllib.request.Request("https://catx.vercel.app" + u, headers={"User-Agent": "Mozilla/5.0"})
    try:
        resp = opener.open(req, timeout=15)
        body = resp.read(200)
        print(f"{u:32} -> {resp.status} matched={resp.headers.get('x-matched-path')} ct={resp.headers.get('content-type')} cache={resp.headers.get('x-vercel-cache')}")
    except urllib.error.HTTPError as err:
        print(f"{u:32} -> {err.code} loc={err.headers.get('location')} matched={err.headers.get('x-matched-path')} cache={err.headers.get('x-vercel-cache')}")
