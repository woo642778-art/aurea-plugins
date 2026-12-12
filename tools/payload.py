#!/usr/bin/env python3
"""Print the `files` array that AureaMCP install_plugin expects for a plugin folder.

usage: payload.py PLUGIN_DIR > payload.json
"""
import base64, json, os, sys

def main():
    root = sys.argv[1]
    files = []
    for dirpath, _, names in os.walk(root):
        for n in sorted(names):
            full = os.path.join(dirpath, n)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if n.lower().endswith((".png", ".jpg", ".jpeg")):
                files.append({"path": rel, "base64": base64.b64encode(open(full, "rb").read()).decode()})
            else:
                files.append({"path": rel, "text": open(full, encoding="utf-8").read()})
    files.sort(key=lambda f: (f["path"] != "plugin.json", f["path"]))
    json.dump(files, sys.stdout, ensure_ascii=False)

if __name__ == "__main__":
    main()
