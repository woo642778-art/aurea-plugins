"""Prints the id of an .aureaplugin; fails when AUREA would not see a package."""
import json, sys, zipfile
try: z = zipfile.ZipFile(sys.argv[1])
except zipfile.BadZipFile: sys.exit(1)
assert z.testzip() is None
j = [n for n in z.namelist() if n.split("/")[-1] == "plugin.json" and n.count("/") <= 1]
if len(j) != 1: sys.exit(1)
print(json.loads(z.read(j[0]))["id"], end="")
