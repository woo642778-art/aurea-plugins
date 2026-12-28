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
