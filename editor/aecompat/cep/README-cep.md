# CEP bridge (AE-compat slice D)

`csinterface.js` is a CSInterface-compatible bridge so an existing CEP
panel script can run inside the AbsentMotion-based editor without Adobe's
CSInterface.js. It works as a browser `<script>` (globals `CSInterface`,
`CSEvent`, `SystemPath`) and under Node (CommonJS export, importable from
`.mjs`).

## API

| Adobe CSInterface | Here |
|---|---|
| `evalScript(script, callback)` | Host bridge → real CEP → mini evaluator (below) |
| `getHostEnvironment()` | `{appName: 'AEFT', appVersion, appLocale, skinInfo, …}` |
| `getSystemPath(SystemPath.X)` | `USER_DATA`, `COMMON_FILES`, `MY_DOCUMENTS`, `APPLICATION`, `EXTENSION`, `HOST_APPLICATION` |
| `addEventListener` / `removeEventListener` / `dispatchEvent(new CSEvent(...))` | Local registry + host forwarding |
| `requestOpenExtension(id, params)` / `closeExtension()` / `getExtensions(ids?)` | Registry of known extensions (self by default) |
| Theme sync | `onThemeChanged(cb)`, `CSInterface.THEME_COLOR_CHANGED_EVENT`, CSS vars `--cep-panel-background` / `--cep-panel-foreground` |
| `getExtensionID()`, `getCurrentApiVersion()`, `getOSInformation()`, `openURLInDefaultBrowser()`, `initResourceBundle()`, `getNetworkPreferences()` | Provided |

## evalScript resolution order

1. **`globalThis.__cepHostEval(script, callback)`** — injected by our
   host; may also return a value or a Promise. This is the path panels
   should end up on in the real editor.
2. **`window.__adobe_cep__.evalScript`** — a genuine CEP host, if present.
3. **Built-in mini ExtendScript evaluator.** It first tries to load slice
   B's `ae_dom.js` by relative path (`../ae_dom.js`, `./ae_dom.js`,
   `../extendscript/ae_dom.js` — where slice B actually landed — or
   `options.aeDomPath`; in a browser, `globalThis.AEDom` / `__aeDom` if
   that script was loaded first) and uses its DOM as `app` (`{app}`,
   `createApp()`/`createAE()`/`createDom()` or a bare app object are all
   accepted; its `File`/`Folder`/`$`/`TextDocument` exports are put in
   script scope too, and a missing `project.name` is shimmed from
   `project.file.name` / the `projectName` option). If the load fails it falls back
   to a small built-in DOM (`app.project.name`, `app.project.numItems`,
   `app.project.item(i)`, `app.project.items.addComp/addFolder`,
   `comp.layers.addText/addSolid/addNull/addCamera/addLight/addShape`,
   `app.version`, undo-group no-ops). The load outcome is always recorded
   on `csInterface.aeDomStatus` — never silent — and
   `new CSInterface({ requireAeDom: true })` turns a failed load into an
   explicit error instead of the fallback.

Callbacks are always asynchronous and receive strings, as in CEP:
numbers/booleans stringified, objects JSON-serialised (internal `_`-fields
and circular references dropped), failures as `"EvalScript error."` with
the detailed message on `csInterface.lastEvalError`. A script that is a
single expression returns its value; statement scripts run but return
`"undefined"` — wrap the value in a final expression if the panel needs it.

## Host integration hooks

- `globalThis.__cepHostEval(script, callback)` — real script execution.
- `globalThis.__cepHostEnvironment` — object or function overriding
  `getHostEnvironment()`.
- `globalThis.__cepSetTheme(skinInfo)` — push a theme change: updates
  `getHostEnvironment().skinInfo`, fires `ThemeColorChanged`, calls
  `onThemeChanged` listeners and mirrors the panel background into CSS
  variables. (Installed by the constructor; broadcasts to all instances.)
- `globalThis.__cepHostDispatchEvent(event)`,
  `__cepHostOpenExtension(id, params)`, `__cepHostCloseExtension(id)`,
  `__cepHostOpenURL(url)` — optional host forwarding.

Constructor options: `extensionId`, `extensionName`, `appName`,
`appVersion`, `appLocale`, `projectName`, `skinInfo`, `systemPaths`,
`extensions`, `app` (inject a DOM directly), `aeDomPath`, `requireAeDom`.

## Limits

- The mini evaluator runs ExtendScript as JavaScript (ExtendScript is an
  ES3 dialect, so ordinary panel scripts work), but it is **not** a full
  AE DOM: only the objects above exist, there is no file I/O, no
  rendering, no `$.global` persistence beyond the module instance.
  Anything beyond that must go through `__cepHostEval`.
- `getExtensions()` only knows extensions registered via constructor
  options (plus the panel itself); there is no extension discovery.
- `openURLInDefaultBrowser()` returns `false` unless the host provides
  `__cepHostOpenURL`.
- Event `scope` is carried on the `CSEvent` but not enforced for local
  listeners; cross-panel routing is the host's job via
  `__cepHostDispatchEvent`.

## Tests

```
node test_cep.mjs
```

Covers evalScript project-name lookup and comp creation, statement
scripts, error convention, host-bridge delegation, event round-trip,
theme hook, system paths and extension lifecycle. The test prints
whether slice B's `ae_dom.js` was loaded or the mini DOM fallback ran.
