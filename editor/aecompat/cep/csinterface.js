/*
 * csinterface.js -- CSInterface-compatible bridge for CEP panels running
 * inside the AbsentMotion-based editor (AE-compat slice D).
 *
 * A real CEP panel loads Adobe's CSInterface.js and talks to the host
 * through window.__adobe_cep__.  This file implements the same surface so
 * an unmodified panel script can run here:
 *
 *   evalScript(script, callback)   host bridge -> real CEP -> mini evaluator
 *   getHostEnvironment()           { appName, appVersion, skinInfo, ... }
 *   getSystemPath(pathType)        SystemPath.* constants
 *   addEventListener / removeEventListener / dispatchEvent (CSEvent)
 *   requestOpenExtension / closeExtension / getExtensions
 *   theme synchronisation hook (ThemeColorChanged + CSS variables)
 *
 * evalScript resolution order:
 *   1. globalThis.__cepHostEval(script, callback) -- injected by our host.
 *   2. window.__adobe_cep__.evalScript            -- a genuine CEP host.
 *   3. Built-in mini ExtendScript evaluator.  It first tries to load
 *      slice B's ae_dom.js by relative path (../ae_dom.js, ./ae_dom.js,
 *      ../extendscript/ae_dom.js) or from globalThis.AEDom / __aeDom and
 *      uses that DOM as `app` when found; otherwise it falls back to the
 *      small built-in DOM below (app.project, items.addComp, layers...).
 *      With { requireAeDom: true } a failed ae_dom.js load is an explicit
 *      "EvalScript error." instead of the fallback.  Either way the load
 *      outcome is recorded on csInterface.aeDomStatus and the detailed
 *      failure on csInterface.lastEvalError; the callback itself follows
 *      Adobe's convention and receives the string "EvalScript error.".
 *
 * Limits: the mini evaluator runs ExtendScript as JavaScript (ExtendScript
 * is an ES3 dialect, so ordinary panel scripts work), but it is NOT a full
 * AE DOM -- only the objects implemented below exist, there is no file I/O,
 * no rendering and no $ .global persistence beyond this module instance.
 * Panels that need more must go through the host bridge (__cepHostEval).
 *
 * Works as a browser <script> (globals CSInterface, CSEvent, SystemPath)
 * and under Node (CommonJS export; importable from .mjs via interop).
 */
(function (global) {
  'use strict';

  var EVAL_ERROR = 'EvalScript error.';
  var THEME_EVENT = 'com.adobe.csxs.events.ThemeColorChanged';

  // ---------------------------------------------------------------------
  // CSEvent / SystemPath (Adobe-shaped constants)
  // ---------------------------------------------------------------------
  function CSEvent(type, scope, appId, extensionId) {
    this.type = type;
    this.scope = scope || 'GLOBAL'; // GLOBAL | APPLICATION
    this.appId = appId || '';
    this.extensionId = extensionId || '';
    this.data = '';
  }

  var SystemPath = {
    USER_DATA: 'userData',
    COMMON_FILES: 'commonFiles',
    MY_DOCUMENTS: 'myDocuments',
    APPLICATION: 'application',
    EXTENSION: 'extension',
    HOST_APPLICATION: 'hostApplication',
  };

  // ---------------------------------------------------------------------
  // Mini ExtendScript DOM (fallback when ae_dom.js is unavailable)
  // ---------------------------------------------------------------------
  function CompItem(name, width, height, pixelAspect, duration, frameRate) {
    this.typeName = 'Composition';
    this.name = name;
    this.width = width;
    this.height = height;
    this.pixelAspect = pixelAspect == null ? 1 : pixelAspect;
    this.duration = duration;
    this.frameRate = frameRate;
    this.workAreaStart = 0;
    this.workAreaDuration = duration;
    this.bgColor = [0, 0, 0];
    this._layers = [];
    var self = this;
    this.layers = {
      addSolid: function (color, layerName, w, h, pa, dur) {
        return self._addLayer({ typeName: 'Layer', name: layerName,
          width: w, height: h, solidColor: color, duration: dur });
      },
      addText: function (text) {
        return self._addLayer({ typeName: 'TextLayer',
          name: text || 'Text', text: text || '' });
      },
      addNull: function (dur) {
        return self._addLayer({ typeName: 'Layer', name: 'Null Object',
          nullLayer: true, duration: dur });
      },
      addCamera: function (layerName, center) {
        return self._addLayer({ typeName: 'CameraLayer', name: layerName,
          centerPoint: center });
      },
      addLight: function (layerName, center) {
        return self._addLayer({ typeName: 'LightLayer', name: layerName,
          centerPoint: center });
      },
      addShape: function () {
        return self._addLayer({ typeName: 'ShapeLayer', name: 'Shape Layer' });
      },
    };
    Object.defineProperty(this.layers, 'length', {
      get: function () { return self._layers.length; },
    });
  }
  CompItem.prototype._addLayer = function (layer) {
    layer.index = 1; // AE inserts new layers at the top (index 1)
    layer.containingComp = this;
    layer.enabled = true;
    layer.inPoint = 0;
    layer.outPoint = this.duration;
    layer.startTime = 0;
    this._layers.unshift(layer);
    this._layers.forEach(function (l, i) { l.index = i + 1; });
    return layer;
  };
  Object.defineProperty(CompItem.prototype, 'numLayers', {
    get: function () { return this._layers.length; },
  });
  CompItem.prototype.layer = function (indexOrName) {
    if (typeof indexOrName === 'number') return this._layers[indexOrName - 1] || null;
    for (var i = 0; i < this._layers.length; i++) {
      if (this._layers[i].name === indexOrName) return this._layers[i];
    }
    return null;
  };
  CompItem.prototype.openInViewer = function () { return true; };

  function FolderItem(name) {
    this.typeName = 'Folder';
    this.name = name;
    this._items = [];
  }
  Object.defineProperty(FolderItem.prototype, 'numItems', {
    get: function () { return this._items.length; },
  });

  function createMiniApp(options) {
    options = options || {};
    var project = {
      typeName: 'Project',
      file: null, // { name, fsName } once the host saves/opens a project
      activeItem: null,
      _items: [],
      _name: options.projectName || 'Untitled Project',
    };
    // AE exposes the name only via project.file.name; panels in the wild
    // also read project.name, so provide both.
    Object.defineProperty(project, 'name', {
      get: function () {
        return project.file && project.file.name ? project.file.name : project._name;
      },
      set: function (v) { project._name = v; },
      enumerable: true,
    });
    Object.defineProperty(project, 'numItems', {
      get: function () { return project._items.length; },
      enumerable: true,
    });
    project.item = function (index) { // 1-based, as in AE
      return project._items[index - 1] || null;
    };
    project.items = {
      addComp: function (name, width, height, pixelAspect, duration, frameRate) {
        var comp = new CompItem(name, width, height, pixelAspect, duration, frameRate);
        comp.parentFolder = project.rootFolder;
        project._items.push(comp);
        project.rootFolder._items.push(comp);
        project.activeItem = comp;
        return comp;
      },
      addFolder: function (name) {
        var folder = new FolderItem(name);
        folder.parentFolder = project.rootFolder;
        project._items.push(folder);
        project.rootFolder._items.push(folder);
        return folder;
      },
    };
    Object.defineProperty(project.items, 'length', {
      get: function () { return project._items.length; },
    });
    project.rootFolder = new FolderItem('Root');
    project.close = function () { return true; };
    project.save = function () { return true; };

    return {
      version: options.appVersion || '24.0.0',
      buildName: 'AbsentMotion AE-compat',
      buildNumber: 0,
      isoLanguage: 'en_US',
      project: project,
      activeViewer: null,
      beginUndoGroup: function () {},
      endUndoGroup: function () {},
      newProject: function () {
        var fresh = createMiniApp(options);
        this.project = fresh.project;
        return this.project;
      },
      open: function () { return project; },
      quit: function () {},
      // ExtendScript globals panels commonly touch:
      CompItem: CompItem,
      FolderItem: FolderItem,
    };
  }

  // Try to obtain slice B's ae_dom.js.  Returns { app, path, error }.
  function loadAeDom(explicitPath) {
    var candidates = explicitPath
      ? [explicitPath]
      : ['../ae_dom.js', './ae_dom.js', '../extendscript/ae_dom.js'];
    var errors = [];
    if (typeof require === 'function') {
      for (var i = 0; i < candidates.length; i++) {
        try {
          var mod = require(candidates[i]);
          var app = appFromModule(mod);
          if (app) return { app: app, path: candidates[i], error: null, module: mod };
          errors.push(candidates[i] + ': loaded but exposed no app/createApp');
        } catch (e) {
          errors.push(candidates[i] + ': ' + (e && e.message ? e.message : e));
        }
      }
    }
    var fromGlobal = appFromModule(global.AEDom || global.__aeDom || null);
    if (fromGlobal) return { app: fromGlobal, path: '(global AEDom)', error: null };
    if (typeof require !== 'function') {
      errors.push('no require() and no global AEDom (load ae_dom.js before csinterface.js)');
    }
    return { app: null, path: null, error: errors.join('; ') };
  }

  function appFromModule(mod) {
    if (!mod) return null;
    if (mod.project) return mod;                       // the app itself
    if (mod.app && mod.app.project) return mod.app;    // { app }
    var factory = mod.createApp || mod.createAE || mod.createDom ||
                  (mod.default && (mod.default.createApp || mod.default));
    if (typeof factory === 'function') {
      var made = factory();
      if (made && made.project) return made;
      if (made && made.app && made.app.project) return made.app;
    }
    if (mod.default && mod.default.project) return mod.default;
    return null;
  }

  function serializeResult(value) {
    if (value === undefined) return 'undefined';
    if (value === null) return 'null';
    var t = typeof value;
    if (t === 'string') return value;
    if (t === 'number' || t === 'boolean') return String(value);
    // DOM objects often expose name/typeName via non-enumerable getters
    // (ae_dom.js does); surface them so panels get a useful payload.
    if (typeof value.name === 'string' || typeof value.typeName === 'string') {
      var shallow = {};
      if (value.name !== undefined) shallow.name = value.name;
      if (value.typeName !== undefined) shallow.typeName = value.typeName;
      Object.keys(value).forEach(function (k) { shallow[k] = value[k]; });
      value = shallow;
    }
    try {
      var seen = [];
      return JSON.stringify(value, function (key, v) {
        if (key.charAt(0) === '_') return undefined; // internal bookkeeping
        if (typeof v === 'function') return undefined;
        if (v && typeof v === 'object') {
          if (seen.indexOf(v) !== -1) return undefined; // circular (parentFolder…)
          seen.push(v);
        }
        return v;
      });
    } catch (e) {
      return String(value);
    }
  }

  function defaultSkinInfo() {
    function rgb(r, g, b) {
      return { type: 1, antialiasLevel: 0,
               color: { red: r, green: g, blue: b, alpha: 255 } };
    }
    return {
      baseFontFamily: 'Adobe Clean',
      baseFontSize: 12,
      appBarBackgroundColor: rgb(35, 35, 35),
      panelBackgroundColor: rgb(35, 35, 35),
      appBarBackgroundColorSRGB: rgb(35, 35, 35),
      panelBackgroundColorSRGB: rgb(35, 35, 35),
      systemHighlightColor: rgb(46, 140, 255),
    };
  }

  // ---------------------------------------------------------------------
  // CSInterface
  // ---------------------------------------------------------------------
  function CSInterface(options) {
    options = options || {};
    this._extensionId = options.extensionId || 'com.aurea.cep.panel';
    this._appName = options.appName || 'AEFT';
    this._appVersion = options.appVersion || '24.0.0';
    this._appLocale = options.appLocale || 'en_US';
    this._requireAeDom = !!options.requireAeDom;
    this._listeners = {};        // type -> [fn]
    this._themeListeners = [];
    this._closed = false;
    this._skinInfo = options.skinInfo || defaultSkinInfo();
    this._systemPaths = options.systemPaths || {};
    this._extensions = (options.extensions || []).slice();
    if (!this._extensions.some(function (e) { return e.id === this._extensionId; }, this)) {
      this._extensions.push({
        id: this._extensionId,
        name: options.extensionName || 'AUREA CEP Panel',
        mainPath: '',
        basePath: this.getSystemPath(SystemPath.EXTENSION),
        windowType: 'Panel',
        width: 320, height: 480, minWidth: 200, minHeight: 200,
        maxWidth: 0, maxHeight: 0,
        defaultExtensionDataXml: '',
        specialExtensionDataXml: '',
        requiredRuntimeList: [{ name: 'CSXS', version: '11.0' }],
        isAutoVisible: true,
        isPluginExtension: false,
      });
    }
    this.lastEvalError = null;

    // Mini evaluator state (lazy: only built if a script actually runs).
    this._aeDomPath = options.aeDomPath || null;
    this._app = options.app || null; // host may inject its DOM directly
    this.aeDomStatus = this._app
      ? { loaded: true, path: '(injected app)', error: null }
      : { loaded: false, path: null, error: 'not attempted yet' };
    this._projectName = options.projectName;

    // Host theme hook: the editor calls __cepSetTheme(skinInfo) on change;
    // it broadcasts to every live CSInterface instance.
    CSInterface._instances.push(this);
    global.__cepSetTheme = function (skinInfo) {
      CSInterface._instances.forEach(function (inst) { inst._applyTheme(skinInfo); });
    };
  }

  CSInterface._instances = [];
  CSInterface.THEME_COLOR_CHANGED_EVENT = THEME_EVENT;
  CSInterface.EVAL_ERROR = EVAL_ERROR;

  CSInterface.prototype._hostCep = function () {
    return (global.window && global.window.__adobe_cep__) ||
           global.__adobe_cep__ || null;
  };

  CSInterface.prototype._ensureApp = function () {
    if (this._app) return this._app;
    var loaded = loadAeDom(this._aeDomPath);
    this.aeDomStatus = { loaded: !!loaded.app, path: loaded.path, error: loaded.error };
    if (loaded.app) {
      this._app = loaded.app;
      // Extra ExtendScript globals ae_dom.js exports (File, Folder, $…).
      this._domGlobals = {};
      var mod = loaded.module || {};
      ['$', 'File', 'Folder', 'ImportOptions', 'TextDocument', 'alert',
       'confirm', 'writeLn', 'system'].forEach(function (k) {
        if (mod[k] !== undefined) this._domGlobals[k] = mod[k];
      }, this);
      if (mod.CompItem) this._domGlobals.CompItem = mod.CompItem;
      if (mod.FolderItem) this._domGlobals.FolderItem = mod.FolderItem;
      // ae_dom's Project has no .name (AE only has project.file.name);
      // panels read project.name anyway, so shim it when absent.
      var project = this._app.project;
      if (project && project.name === undefined) {
        var fallbackName = this._projectName || 'Untitled Project';
        try {
          Object.defineProperty(project, 'name', {
            get: function () {
              return project.file && project.file.name
                ? project.file.name : fallbackName;
            },
            enumerable: true,
          });
        } catch (e) { /* frozen DOM: leave as-is */ }
      }
    } else if (this._requireAeDom) {
      throw new Error('ae_dom.js could not be loaded (' + loaded.error + ')');
    } else {
      this._app = createMiniApp({ appVersion: this._appVersion,
                                  projectName: this._projectName });
    }
    return this._app;
  };

  // The DOM the mini evaluator runs against (exposed for host/tests).
  Object.defineProperty(CSInterface.prototype, 'app', {
    get: function () { return this._ensureApp(); },
  });

  CSInterface.prototype.evalScript = function (script, callback) {
    var self = this;
    var done = typeof callback === 'function' ? callback : function () {};
    var deliver = function (result) {
      // CEP callbacks are always asynchronous.
      if (typeof queueMicrotask === 'function') queueMicrotask(function () { done(result); });
      else setTimeout(function () { done(result); }, 0);
    };

    // 1. Our host bridge.
    if (typeof global.__cepHostEval === 'function') {
      try {
        var returned = global.__cepHostEval(script, function (result) {
          deliver(result == null ? 'undefined' : String(result));
        });
        if (returned && typeof returned.then === 'function') {
          returned.then(function (v) { deliver(serializeResult(v)); },
                        function (e) { self.lastEvalError = String(e && e.message || e);
                                       deliver(EVAL_ERROR); });
        } else if (returned !== undefined) {
          deliver(serializeResult(returned));
        }
      } catch (e) {
        this.lastEvalError = String(e && e.message || e);
        deliver(EVAL_ERROR);
      }
      return;
    }

    // 2. A genuine CEP host.
    var cep = this._hostCep();
    if (cep && typeof cep.evalScript === 'function') {
      cep.evalScript(script, function (result) { deliver(String(result)); });
      return;
    }

    // 3. Built-in mini ExtendScript evaluator.
    try {
      var app = this._ensureApp();
      var scope = { app: app, CompItem: CompItem, FolderItem: FolderItem,
                    $: { global: global, os: 'AbsentMotion',
                         version: app.version } };
      var extra = this._domGlobals || {};
      Object.keys(extra).forEach(function (k) { scope[k] = extra[k]; });
      var names = Object.keys(scope);
      var values = names.map(function (k) { return scope[k]; });
      var expr = String(script).replace(/[\s;]+$/, '');
      var value;
      try {
        var fn = new Function(names.join(','),
          '"use strict";\nreturn (\n' + expr + '\n);');
        value = fn.apply(null, values);
      } catch (exprError) {
        // A runtime error in a valid expression is final -- re-running it
        // as a body would repeat side effects (e.g. addComp twice).
        if (!(exprError instanceof SyntaxError)) throw exprError;
        // Not a single expression (statements, var decls…): run as a body.
        // A trailing expression statement's value is lost, matching how
        // ExtendScript returns the last evaluated value only loosely;
        // panels that need a value wrap it or use a final expression.
        var body = new Function(names.join(','), '"use strict";\n' + script);
        try {
          value = body.apply(null, values);
        } catch (bodyError) {
          // Report whichever error is more informative: if the script
          // looks like statements, the body error is the real one.
          throw /;|\bvar\b|\bfunction\b/.test(script) ? bodyError : exprError;
        }
      }
      this.lastEvalError = null;
      deliver(serializeResult(value));
    } catch (e) {
      this.lastEvalError = String(e && e.message || e);
      deliver(EVAL_ERROR);
    }
  };

  CSInterface.prototype.getHostEnvironment = function () {
    var cep = this._hostCep();
    if (cep && typeof cep.getHostEnvironment === 'function') {
      try { return JSON.parse(cep.getHostEnvironment()); } catch (e) { /* fall through */ }
    }
    if (global.__cepHostEnvironment) {
      return typeof global.__cepHostEnvironment === 'function'
        ? global.__cepHostEnvironment() : global.__cepHostEnvironment;
    }
    return {
      appName: this._appName,
      appVersion: this._appVersion,
      appLocale: this._appLocale,
      appUILocale: this._appLocale,
      appId: this._appName,
      isAppOnline: true,
      skinInfo: this._skinInfo,
    };
  };

  CSInterface.prototype.getSystemPath = function (pathType) {
    var cep = this._hostCep();
    if (cep && typeof cep.getSystemPath === 'function') {
      try { return cep.getSystemPath(pathType); } catch (e) { /* fall through */ }
    }
    if (this._systemPaths[pathType]) return this._systemPaths[pathType];
    var home = '';
    var extDir = '';
    if (typeof process !== 'undefined' && process.env) {
      home = process.env.HOME || process.env.USERPROFILE || '';
    }
    if (typeof __dirname !== 'undefined') extDir = __dirname;
    switch (pathType) {
      case SystemPath.USER_DATA: return home ? home + '/.aurea/cep/userData' : '';
      case SystemPath.COMMON_FILES: return home ? home + '/.aurea/cep/commonFiles' : '';
      case SystemPath.MY_DOCUMENTS: return home ? home + '/Documents' : '';
      case SystemPath.APPLICATION: return extDir;
      case SystemPath.EXTENSION: return extDir;
      case SystemPath.HOST_APPLICATION: return extDir;
      default: return '';
    }
  };

  CSInterface.prototype.addEventListener = function (type, listener) {
    if (typeof listener !== 'function') return;
    (this._listeners[type] = this._listeners[type] || []).push(listener);
    var cep = this._hostCep();
    if (cep && typeof cep.addEventListener === 'function') {
      cep.addEventListener(type, listener);
    }
  };

  CSInterface.prototype.removeEventListener = function (type, listener) {
    var list = this._listeners[type] || [];
    this._listeners[type] = list.filter(function (fn) { return fn !== listener; });
    var cep = this._hostCep();
    if (cep && typeof cep.removeEventListener === 'function') {
      cep.removeEventListener(type, listener);
    }
  };

  CSInterface.prototype.dispatchEvent = function (event) {
    if (!event || !event.type) return false;
    if (!event.appId) event.appId = this._appName;
    if (!event.extensionId) event.extensionId = this._extensionId;
    var cep = this._hostCep();
    if (cep && typeof cep.dispatchEvent === 'function') {
      cep.dispatchEvent(JSON.stringify(event));
    }
    if (typeof global.__cepHostDispatchEvent === 'function') {
      global.__cepHostDispatchEvent(event);
    }
    var list = (this._listeners[event.type] || []).slice();
    for (var i = 0; i < list.length; i++) list[i](event);
    if (event.type === THEME_EVENT) this._notifyThemeListeners(event);
    return list.length > 0;
  };

  // --- theme synchronisation -------------------------------------------
  // Panels call onThemeChanged(cb) (or listen for THEME_EVENT); the host
  // pushes changes via globalThis.__cepSetTheme(skinInfo), which updates
  // getHostEnvironment().skinInfo, fires the event and mirrors the panel
  // background into CSS variables when a document is present.
  CSInterface.prototype.onThemeChanged = function (listener) {
    this._themeListeners.push(listener);
    return listener;
  };
  CSInterface.prototype._notifyThemeListeners = function (event) {
    var skin = this._skinInfo;
    this._themeListeners.slice().forEach(function (fn) { fn(skin, event); });
  };
  CSInterface.prototype._applyTheme = function (skinInfo) {
    if (skinInfo) this._skinInfo = skinInfo;
    var c = this._skinInfo.panelBackgroundColor &&
            this._skinInfo.panelBackgroundColor.color;
    if (c && typeof document !== 'undefined' && document.documentElement) {
      var style = document.documentElement.style;
      style.setProperty('--cep-panel-background',
        'rgb(' + c.red + ',' + c.green + ',' + c.blue + ')');
      var lum = 0.2126 * c.red + 0.7152 * c.green + 0.0722 * c.blue;
      style.setProperty('--cep-panel-foreground', lum > 128 ? '#222' : '#e8e8e8');
      if (document.body) document.body.style.backgroundColor =
        'rgb(' + c.red + ',' + c.green + ',' + c.blue + ')';
    }
    var event = new CSEvent(THEME_EVENT, 'APPLICATION', this._appName, this._extensionId);
    event.data = JSON.stringify(this._skinInfo);
    var list = (this._listeners[THEME_EVENT] || []).slice();
    for (var i = 0; i < list.length; i++) list[i](event);
    this._notifyThemeListeners(event);
  };

  // --- extension lifecycle ----------------------------------------------
  CSInterface.prototype.requestOpenExtension = function (extensionId, params) {
    if (typeof global.__cepHostOpenExtension === 'function') {
      return !!global.__cepHostOpenExtension(extensionId, params || '');
    }
    var cep = this._hostCep();
    if (cep && typeof cep.requestOpenExtension === 'function') {
      cep.requestOpenExtension(extensionId, params || '');
      return true;
    }
    var known = this._extensions.some(function (e) { return e.id === extensionId; });
    if (known && extensionId === this._extensionId) this._closed = false;
    return known;
  };

  CSInterface.prototype.closeExtension = function () {
    if (typeof global.__cepHostCloseExtension === 'function') {
      global.__cepHostCloseExtension(this._extensionId);
    } else {
      var cep = this._hostCep();
      if (cep && typeof cep.closeExtension === 'function') cep.closeExtension();
    }
    this._closed = true;
  };

  CSInterface.prototype.getExtensions = function (extensionIds) {
    var cep = this._hostCep();
    if (cep && typeof cep.getExtensions === 'function') {
      try {
        return JSON.parse(cep.getExtensions(JSON.stringify(extensionIds || [])));
      } catch (e) { /* fall through */ }
    }
    if (!extensionIds || !extensionIds.length) return this._extensions.slice();
    return this._extensions.filter(function (e) {
      return extensionIds.indexOf(e.id) !== -1;
    });
  };

  // --- misc surface panels commonly probe --------------------------------
  CSInterface.prototype.getExtensionID = function () { return this._extensionId; };
  CSInterface.prototype.getCurrentApiVersion = function () {
    return { major: 11, minor: 0, micro: 0 };
  };
  CSInterface.prototype.getOSInformation = function () {
    if (typeof process !== 'undefined' && process.platform) {
      return process.platform + ' ' + process.arch;
    }
    return (global.navigator && global.navigator.userAgent) || 'unknown';
  };
  CSInterface.prototype.openURLInDefaultBrowser = function (url) {
    if (typeof global.__cepHostOpenURL === 'function') {
      return !!global.__cepHostOpenURL(url);
    }
    return false; // no browser to open from inside the editor
  };
  CSInterface.prototype.initResourceBundle = function () { return {}; };
  CSInterface.prototype.getNetworkPreferences = function () {
    return { isAdminOnline: true, isAppOnline: true };
  };

  // ---------------------------------------------------------------------
  global.CSInterface = CSInterface;
  global.CSEvent = CSEvent;
  global.SystemPath = SystemPath;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { CSInterface: CSInterface, CSEvent: CSEvent,
                       SystemPath: SystemPath, createMiniApp: createMiniApp,
                       EVAL_ERROR: EVAL_ERROR, THEME_EVENT: THEME_EVENT };
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
