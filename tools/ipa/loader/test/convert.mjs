// node convert.mjs IN.json OUT.json: what convert.js does inside the app.
import { readFileSync, writeFileSync } from "fs";
import { runInNewContext } from "vm";
const box = {};
runInNewContext(readFileSync(process.env.CONVERT_JS, "utf8") + "\nthis.AX = AX;", box);
writeFileSync(process.argv[3], box.AX.convertJson(readFileSync(process.argv[2], "utf8")));
