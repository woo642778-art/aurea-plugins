"""CEP panel hosting core (residual slice D, item 2).

A .zxp is a zip with CSXS/manifest.xml naming the panel HTML entry.
The host (patch 0037, CepPanel.kt) renders that HTML in a WebView
with JavaScript on, network/file access off, and injects, before the
panel's own scripts:

  1. assets/aecompat/csinterface.js (the CSInterface surface),
  2. a bridge defining ``window.__cepHostEval(script, callback)``
     which forwards to the native ``__cepHost.evalScript`` JS
     interface; the native side runs the ExtendScript through
     AeCompat (QuickJS + AE DOM), applies the change log to a scene
     (ae_apply), stores it as a project, and calls back with the
     JSON report string.  ``window.__adobe_cep__`` is also defined
     so panels that probe for a genuine CEP host take the same path.

This module is the reference implementation of the parts that are
pure logic: manifest parsing, entry resolution, bridge script
generation, and the request policy (which URLs the WebView may
load).  The Kotlin side mirrors it; golden vectors pin both.
"""
from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET

MANIFEST_PATHS = ("CSXS/manifest.xml", "csxs/manifest.xml")


def parse_manifest(xml_text):
    """CSXS manifest -> {id, name, mainPath, width, height, ...}.

    Namespace-agnostic (real manifests use the Adobe CSXS namespace,
    hand-written ones often omit it).
    """
    root = ET.fromstring(xml_text)
    def local(tag):
        return tag.rsplit("}", 1)[-1]
    out = {"id": None, "name": None, "mainPath": None, "width": 320,
           "height": 480, "host": None, "hosts": []}
    for el in root.iter():
        name = local(el.tag)
        if name == "Extension" and out["id"] is None:
            out["id"] = el.get("Id") or el.get("id")
        elif name == "ExtensionBundleName":
            out["name"] = (el.text or "").strip() or out["name"]
        elif name == "Menu":
            out["name"] = out["name"] or (el.text or "").strip()
        elif name == "MainPath":
            out["mainPath"] = (el.text or "").strip().lstrip("./")
        elif name == "Width":
            try:
                out["width"] = int(float(el.text))
            except (TypeError, ValueError):
                pass
        elif name == "Height":
            try:
                out["height"] = int(float(el.text))
            except (TypeError, ValueError):
                pass
        elif name == "Host":
            host = el.get("Name")
            if host:
                out["hosts"].append(host)
    out["host"] = out["hosts"][0] if out["hosts"] else None
    if not out["mainPath"]:
        raise ValueError("CEP manifest has no MainPath")
    return out


def read_zxp(data: bytes):
    """Parse a .zxp package: manifest + entry HTML + file list.

    Raises ValueError on anything that is not a CEP package, so the
    importer can fall through to its other package handlers.
    """
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ValueError(f"not a zip package: {e}") from e
    names = zf.namelist()
    manifest_name = next((n for n in names
                          if n.lower() in MANIFEST_PATHS), None)
    if manifest_name is None:
        raise ValueError("no CSXS/manifest.xml: not a CEP extension")
    manifest = parse_manifest(zf.read(manifest_name).decode("utf-8", "replace"))
    entry = manifest["mainPath"]
    if entry not in names:
        # Manifests sometimes point at ./index.html style paths with a
        # leading folder; resolve by suffix before giving up.
        suffix = "/" + entry
        match = next((n for n in names if n.endswith(suffix)), None)
        if match is None:
            raise ValueError(f"CEP entry '{entry}' not in package")
        entry = match
    html = zf.read(entry).decode("utf-8", "replace")
    files = {n: zf.read(n) for n in names if not n.endswith("/")}
    return {"manifest": manifest, "entry": entry, "html": html,
            "files": files}


def bridge_script(extension_id=""):
    """JS injected ahead of panel scripts (mirrored in CepPanel.kt).

    Defines __cepHostEval + __adobe_cep__ on top of the native
    __cepHost interface.  Callbacks are queued by id because the
    native side answers asynchronously (script run + scene apply).
    """
    ext = re.sub(r"[^A-Za-z0-9_.-]", "", extension_id or "")
    return (
        "(function(){\n"
        "  var seq=0, pending={};\n"
        "  window.__cepHostCallback=function(id,result){\n"
        "    var cb=pending[id]; delete pending[id];\n"
        "    if(cb) cb(result);\n"
        "  };\n"
        "  window.__cepHostEval=function(script,callback){\n"
        "    var id=++seq;\n"
        "    if(callback) pending[id]=callback;\n"
        "    try{ window.__cepHost.evalScript(id,String(script)); }\n"
        "    catch(e){ window.__cepHostCallback(id,'EvalScript error.'); }\n"
        "  };\n"
        "  window.__adobe_cep__={\n"
        "    evalScript:function(script,callback){\n"
        "      window.__cepHostEval(script,callback); },\n"
        f"    getExtensionId:function(){{ return '{ext}'; }},\n"
        "    getHostEnvironment:function(){\n"
        "      return JSON.stringify({appName:'AEFT',appVersion:'0.0',"
        "appLocale:'en_US',appUILocale:'en_US',isAppOnline:true}); },\n"
        "    addEventListener:function(){},removeEventListener:function(){},\n"
        "    dispatchEvent:function(){},requestOpenExtension:function(){},\n"
        "    closeExtension:function(){ window.__cepHost.close(); }\n"
        "  };\n"
        "})();\n"
    )


def inject_bridge(html, csinterface_js, extension_id=""):
    """Insert csinterface + bridge as the first scripts in <head>.

    Panels load their own CSInterface.js copy later; ours defines the
    globals first and the panel copy (same surface) may overwrite
    CSInterface itself, but __cepHostEval/__adobe_cep__ stay, which
    is what csinterface.js routes through.
    """
    injection = ("<script>\n" + csinterface_js + "\n</script>\n"
                 "<script>\n" + bridge_script(extension_id) + "</script>\n")
    m = re.search(r"<head[^>]*>", html, re.I)
    if m:
        return html[:m.end()] + "\n" + injection + html[m.end():]
    m = re.search(r"<html[^>]*>", html, re.I)
    if m:
        return html[:m.end()] + "\n<head>" + injection + "</head>" + html[m.end():]
    return injection + html


def url_policy(url, entry):
    """WebView request policy: only package files may load.

    Returns 'package:<path>' for a file inside the .zxp (served from
    memory by shouldInterceptRequest), 'block' for everything else
    (network, file://, data: navigations).  Panels are untrusted
    code: no network, no disk, exactly like the script host.
    """
    if not url:
        return "block"
    lowered = url.lower()
    # Package files are addressed under the synthetic origin the host
    # loads the entry with; check it before the network block.
    prefix = "https://cep.invalid/"
    if lowered.startswith(prefix):
        path = url[len(prefix):].split("#")[0].split("?")[0]
        # Resolve relative to the entry folder.
        if path.startswith("../") or "/../" in path:
            return "block"
        return "package:" + path
    if lowered.startswith(("http://", "https://", "file://", "ftp://")):
        return "block"
    if lowered.startswith("about:blank"):
        return "package:" + entry
    return "block"


# ------------------------------------------------------------------
# Desktop CEP hosting (2026-12-29): the desktop build is JVM Compose
# with no embedded WebView and no JavaFX dependency, so the panel
# runs in the system browser against a loopback-only HTTP server
# owned by the editor process.  This is the reference implementation;
# patch 0044 mirrors it in Kotlin (CepPanelPc.kt).
#
# Security contract (panel code is untrusted, other local processes
# and websites are too):
#   * bind 127.0.0.1 only, ephemeral port;
#   * every route lives under /s/<token>/ with a per-session random
#     token (32 hex chars) that only the opened browser URL knows;
#   * Host header must be the loopback authority (DNS-rebinding
#     guard);
#   * evalScript additionally requires the X-Cep-Token header and a
#     same-origin (or absent) Origin, so a random website cannot
#     POST scripts to the loopback server (it cannot read the token
#     and a custom header forces a CORS preflight we never grant);
#   * only package files are served, path traversal is rejected,
#     responses carry a restrictive CSP + no-store + nosniff, and
#     the panel gets no network beyond this origin -- the same
#     policy as the Android/iOS WebViews.
# Limits, honestly: the panel is a browser tab, not an embedded
# panel (no docking, window.close may be ignored by the browser);
# panels needing network/file access fail exactly as on mobile.

DESKTOP_CSP = (
    "default-src 'self' data: blob:; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
)
DESKTOP_TOKEN_HEADER = "X-Cep-Token"
DESKTOP_MAX_SCRIPT_BYTES = 1_000_000


def desktop_bridge_script(extension_id="", token=""):
    """Bridge injected ahead of panel scripts on desktop.

    Same __cepHostEval/__adobe_cep__ surface as bridge_script, but
    evalScript POSTs the script to the loopback server (fetch) and
    the response body is the result string.  The token is embedded
    here; it protects against other origins/processes, not against
    the panel itself (evalScript is the panel's intended API)."""
    ext = re.sub(r"[^A-Za-z0-9_.-]", "", extension_id or "")
    tok = re.sub(r"[^A-Za-z0-9]", "", token or "")
    return (
        "(function(){\n"
        f"  var token='{tok}';\n"
        "  window.__cepHostEval=function(script,callback){\n"
        "    fetch('__cep/eval',{method:'POST',"
        f"headers:{{'{DESKTOP_TOKEN_HEADER}':token,"
        "'Content-Type':'text/plain;charset=utf-8'},"
        "body:String(script)})\n"
        "      .then(function(r){ return r.text(); })\n"
        "      .then(function(t){ if(callback) callback(t); })\n"
        "      .catch(function(){ if(callback) "
        "callback('EvalScript error.'); });\n"
        "  };\n"
        "  window.__adobe_cep__={\n"
        "    evalScript:function(script,callback){\n"
        "      window.__cepHostEval(script,callback); },\n"
        f"    getExtensionId:function(){{ return '{ext}'; }},\n"
        "    getHostEnvironment:function(){\n"
        "      return JSON.stringify({appName:'AEFT',appVersion:'0.0',"
        "appLocale:'en_US',appUILocale:'en_US',"
        "isAppOnline:true}); },\n"
        "    addEventListener:function(){},removeEventListener:function(){},\n"
        "    dispatchEvent:function(){},requestOpenExtension:function(){},\n"
        "    closeExtension:function(){\n"
        "      fetch('__cep/close',{method:'POST',"
        f"headers:{{'{DESKTOP_TOKEN_HEADER}':token}}}})"
        ".catch(function(){}); window.close(); }\n"
        "  };\n"
        "})();\n"
    )


def inject_desktop_bridge(html, csinterface_js, extension_id, token):
    injection = ("<script>\n" + csinterface_js + "\n</script>\n"
                 "<script>\n"
                 + desktop_bridge_script(extension_id, token)
                 + "</script>\n")
    m = re.search(r"<head[^>]*>", html, re.I)
    if m:
        return html[:m.end()] + "\n" + injection + html[m.end():]
    m = re.search(r"<html[^>]*>", html, re.I)
    if m:
        return (html[:m.end()] + "\n<head>" + injection + "</head>"
                + html[m.end():])
    return injection + html


def desktop_package_path(rest):
    """Package path for the part after /s/<token>/, or None."""
    if not rest or rest.startswith("/") or "\\" in rest:
        return None
    parts = rest.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    return rest


class DesktopCepServer:
    """Loopback CEP panel server (reference for patch 0044).

    files: {package path: bytes}; entry: entry path; entry_html:
    already bridge-injected HTML for the entry; eval_script:
    callable(script:str)->str; on_close: optional callable."""

    def __init__(self, files, entry, entry_html, eval_script,
                 on_close=None, token=None):
        import secrets
        self.files = files
        self.entry = entry
        self.entry_html = entry_html
        self.eval_script = eval_script
        self.on_close = on_close
        self.token = token or secrets.token_hex(16)
        self._httpd = None
        self.port = None

    @property
    def url(self):
        return (f"http://127.0.0.1:{self.port}/s/{self.token}/"
                f"{self.entry}")

    def start(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from urllib.parse import unquote, urlsplit

        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _send(self, code, body=b"", ctype="text/plain"):
                if isinstance(body, str):
                    body = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", DESKTOP_CSP)
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def _route(self):
                """Rest after /s/<token>/, or None to 404."""
                host = self.headers.get("Host", "")
                if host not in (f"127.0.0.1:{server.port}",
                                f"localhost:{server.port}"):
                    return None
                path = unquote(urlsplit(self.path).path)
                prefix = f"/s/{server.token}/"
                if not path.startswith(prefix):
                    return None
                return path[len(prefix):]

            def _token_ok(self):
                if self.headers.get(DESKTOP_TOKEN_HEADER) != server.token:
                    return False
                origin = self.headers.get("Origin")
                return origin is None or origin in (
                    f"http://127.0.0.1:{server.port}",
                    f"http://localhost:{server.port}")

            def do_GET(self):
                rest = self._route()
                path = desktop_package_path(rest) if rest else None
                if path is None:
                    return self._send(404, "not found")
                if path == server.entry:
                    return self._send(200, server.entry_html,
                                      "text/html; charset=utf-8")
                data = server.files.get(path)
                if data is None:
                    return self._send(404, "not found")
                return self._send(200, data, _mime_type(path))

            def do_POST(self):
                rest = self._route()
                if rest not in ("__cep/eval", "__cep/close") \
                        or not self._token_ok():
                    return self._send(404, "not found")
                length = int(self.headers.get("Content-Length") or 0)
                if length > DESKTOP_MAX_SCRIPT_BYTES:
                    return self._send(413, "EvalScript error.")
                body = self.rfile.read(length) if length else b""
                if rest == "__cep/close":
                    self._send(200, "ok")
                    if server.on_close:
                        server.on_close()
                    return
                try:
                    result = server.eval_script(
                        body.decode("utf-8", "replace"))
                except Exception:
                    result = "EvalScript error."
                return self._send(200, result,
                                  "text/plain; charset=utf-8")

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        threading.Thread(target=self._httpd.serve_forever,
                         daemon=True).start()
        return self.url

    def stop(self):
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None


def _mime_type(path):
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    return {
        "html": "text/html; charset=utf-8",
        "htm": "text/html; charset=utf-8",
        "js": "text/javascript", "mjs": "text/javascript",
        "css": "text/css", "json": "application/json",
        "png": "image/png", "jpg": "image/jpeg",
        "jpeg": "image/jpeg", "gif": "image/gif",
        "svg": "image/svg+xml", "woff": "font/woff",
        "woff2": "font/woff2", "ttf": "font/ttf",
    }.get(ext, "application/octet-stream")
