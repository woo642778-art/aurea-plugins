/*
 * scriptui.js — ScriptUI compatibility layer (slice B).
 *
 * Declarative only: Window/Panel and their controls are collected into a
 * plain control tree (children / parent / text / value / selection / ...)
 * that the editor host renders natively. This file performs NO rendering,
 * NO layout and NO event loop — actual rendering is entirely the host's
 * responsibility. show()/close()/center() only record state.
 *
 * What scripts get (AE ScriptUI surface, subset):
 *   var win = new Window("palette", "Title");
 *   var grp = win.add("group");
 *   grp.orientation = "column";
 *   var btn = grp.add("button", undefined, "Create");
 *   btn.onClick = function () { ... };
 *   var dd  = grp.add("dropdownlist", undefined, ["A", "B"]);
 *   dd.selection = 0;
 *   win.show();
 *
 * Supported control types: group, panel, button, statictext, edittext,
 * checkbox, radiobutton, dropdownlist, slider, progressbar, listbox.
 *
 * Test/host hooks (not AE APIs):
 *   control.__click()        invoke onClick (checkbox/radio toggle first)
 *   control.__change()       invoke onChange
 *   control.__setValue(v)    set value (clamped for slider/progressbar),
 *                            then invoke onChange
 *   root.__find(nameOrText)  depth-first search by name, then text
 *   root.__walk(fn)          visit every control in the tree
 *   root.__toJSON()          serializable declarative tree (handlers noted
 *                            as hasOnClick/hasOnChange booleans)
 *   __aeScriptUI.windows / .panels / .all   registry of created roots
 *
 * If ae_dom.js is loaded first, creation/show/click events are also noted
 * in app.changeLog (types "scriptui.*"); standalone use works too.
 * Pure JavaScript: QuickJS and Node, no host APIs.
 */
(function (global) {
  'use strict';

  var registry = { windows: [], panels: [], all: [] };
  registry.__reset = function () {
    registry.windows.length = 0;
    registry.panels.length = 0;
    registry.all.length = 0;
  };
  registry.__isDeclarativeOnly = true;

  function note(type, detail) {
    if (global.app && typeof global.app.__log === 'function') {
      global.app.__log(type, detail || {});
    }
  }

  var CONTAINER_TYPES = { group: true, panel: true, window: true };
  var KNOWN_TYPES = {
    group: true, panel: true, button: true, statictext: true,
    edittext: true, checkbox: true, radiobutton: true,
    dropdownlist: true, slider: true, progressbar: true, listbox: true,
  };

  function Control(type, bounds, text, props) {
    props = props || {};
    this.type = type;
    this.bounds = bounds || null;
    this.parent = null;
    this.children = [];
    this.name = props.name || null;
    this.enabled = props.enabled !== false;
    this.visible = props.visible !== false;
    this.alignment = props.alignment || null;
    this.alignChildren = props.alignChildren || null;
    this.orientation = props.orientation ||
      (type === 'group' || type === 'panel' || type === 'window' ? 'column' : null);
    this.spacing = (props.spacing === undefined ? null : props.spacing);
    this.margins = (props.margins === undefined ? null : props.margins);
    this.helpTip = props.helpTip || '';
    this.onClick = null;
    this.onChange = null;
    this.onChanging = null;
    this.__isDeclarativeOnly = true;

    // Type-specific state.
    this.text = '';
    this.value = null;
    this.items = null;       // dropdownlist / listbox
    this._selection = null;  // index into items, or null
    this.minvalue = 0;
    this.maxvalue = 100;

    if (type === 'dropdownlist' || type === 'listbox') {
      this.items = [];
      var initial = Array.isArray(text) ? text : [];
      for (var i = 0; i < initial.length; i++) this._addItem(initial[i]);
      if (typeof text === 'string' && text) this._addItem(text);
    } else if (type === 'checkbox' || type === 'radiobutton') {
      this.text = (text === undefined || text === null) ? '' : String(text);
      this.value = !!props.value;
    } else if (type === 'slider' || type === 'progressbar') {
      if (props.minvalue !== undefined) this.minvalue = props.minvalue;
      if (props.maxvalue !== undefined) this.maxvalue = props.maxvalue;
      var v = (props.value === undefined ? this.minvalue : props.value);
      this.value = this._clamp(v);
    } else if (type === 'edittext' || type === 'statictext' ||
               type === 'button' || type === 'panel') {
      this.text = (text === undefined || text === null) ? '' : String(text);
      if (type === 'edittext') this.value = this.text;
    }
    if (!this.name && this.text) this.name = this.text;
  }

  Control.prototype._clamp = function (v) {
    var n = Number(v);
    if (isNaN(n)) n = this.minvalue;
    if (n < this.minvalue) n = this.minvalue;
    if (n > this.maxvalue) n = this.maxvalue;
    return n;
  };

  Control.prototype._addItem = function (text) {
    var item = {
      text: String(text), index: this.items.length, selected: false,
      parent: this, type: 'item',
    };
    this.items.push(item);
    return item;
  };

  Object.defineProperty(Control.prototype, 'selection', {
    get: function () {
      if (!this.items || this._selection === null) return null;
      return this.items[this._selection] || null;
    },
    set: function (sel) {
      if (!this.items) return;
      var index = null;
      if (typeof sel === 'number') index = sel;
      else if (sel && typeof sel.index === 'number') index = sel.index;
      else if (typeof sel === 'string') {
        for (var i = 0; i < this.items.length; i++) {
          if (this.items[i].text === sel) { index = i; break; }
        }
      }
      if (index === null || index < 0 || index >= this.items.length) {
        this._selection = null;
      } else {
        this._selection = index;
      }
      for (var j = 0; j < this.items.length; j++) {
        this.items[j].selected = (j === this._selection);
      }
    },
  });

  // AE signature: add(type, bounds, text, creationProperties).
  // bounds/text may be omitted; dropdownlist/listbox also accept
  // add("item", text) to append an item, exactly like ScriptUI.
  Control.prototype.add = function (type, bounds, text, props) {
    var kind = String(type).toLowerCase();
    if ((this.type === 'dropdownlist' || this.type === 'listbox') && kind === 'item') {
      var itemText = (typeof bounds === 'string') ? bounds : text;
      return this._addItem(itemText === undefined ? '' : itemText);
    }
    if (!CONTAINER_TYPES[this.type]) {
      throw new Error('ScriptUI: "' + this.type + '" cannot contain controls');
    }
    if (!KNOWN_TYPES[kind]) {
      throw new Error('ScriptUI: unsupported control type "' + type +
        '" (supported: ' + Object.keys(KNOWN_TYPES).join(', ') + ')');
    }
    // Tolerate shifted arguments: add("button", "OK") / add("group", {name:"g"})
    if (typeof bounds === 'string' && text === undefined) {
      text = bounds; bounds = null;
    } else if (bounds && !Array.isArray(bounds) && typeof bounds === 'object' &&
               text === undefined && props === undefined &&
               (bounds.name !== undefined || bounds.orientation !== undefined)) {
      props = bounds; bounds = null;
    }
    var child = new Control(kind, bounds, text, props);
    child.parent = this;
    this.children.push(child);
    note('scriptui.add', { parentType: this.type, controlType: kind, name: child.name });
    return child;
  };

  Control.prototype.remove = function (child) {
    var idx = this.children.indexOf(child);
    if (idx >= 0) {
      this.children.splice(idx, 1);
      child.parent = null;
      return true;
    }
    return false;
  };

  /* ------------------------------------------------------- test/host hooks */

  Control.prototype.__click = function () {
    if (this.type === 'checkbox') this.value = !this.value;
    if (this.type === 'radiobutton') this.value = true;
    note('scriptui.click', { controlType: this.type, name: this.name });
    if (typeof this.onClick === 'function') {
      return this.onClick({ type: 'click', target: this });
    }
    return undefined;
  };
  Control.prototype.click = Control.prototype.__click;

  Control.prototype.__change = function () {
    note('scriptui.change', { controlType: this.type, name: this.name });
    if (typeof this.onChange === 'function') {
      return this.onChange({ type: 'change', target: this });
    }
    return undefined;
  };

  Control.prototype.__setValue = function (v) {
    if (this.type === 'slider' || this.type === 'progressbar') {
      this.value = this._clamp(v);
    } else if (this.type === 'checkbox' || this.type === 'radiobutton') {
      this.value = !!v;
    } else if (this.type === 'edittext') {
      this.text = String(v);
      this.value = this.text;
    } else if (this.type === 'dropdownlist' || this.type === 'listbox') {
      this.selection = v;
    } else {
      this.value = v;
    }
    return this.__change();
  };

  Control.prototype.__walk = function (fn) {
    fn(this);
    for (var i = 0; i < this.children.length; i++) this.children[i].__walk(fn);
  };

  Control.prototype.__find = function (nameOrText) {
    var needle = String(nameOrText);
    var found = null;
    this.__walk(function (c) {
      if (!found && (c.name === needle || c.text === needle)) found = c;
    });
    return found;
  };

  Control.prototype.__toJSON = function () {
    var node = {
      type: this.type,
      name: this.name,
      text: this.text,
      value: (this.type === 'dropdownlist' || this.type === 'listbox')
        ? (this.selection ? this.selection.text : null)
        : this.value,
      enabled: this.enabled,
      visible: this.visible,
      orientation: this.orientation,
      hasOnClick: typeof this.onClick === 'function',
      hasOnChange: typeof this.onChange === 'function',
      children: this.children.map(function (c) { return c.__toJSON(); }),
    };
    if (this.items) {
      node.items = this.items.map(function (i) { return i.text; });
      node.selectionIndex = this._selection;
    }
    if (this.type === 'slider' || this.type === 'progressbar') {
      node.minvalue = this.minvalue;
      node.maxvalue = this.maxvalue;
    }
    if (this.windowType) node.windowType = this.windowType;
    if (this.shown !== undefined) node.shown = this.shown;
    return node;
  };

  /* ------------------------------------------------------------ Window/Panel */

  // new Window("dialog"|"palette"|"window", title, bounds, props)
  function Window(windowType, title, bounds, props) {
    Control.call(this, 'window', bounds, title, props);
    this.windowType = String(windowType || 'palette').toLowerCase();
    if (['dialog', 'palette', 'window'].indexOf(this.windowType) < 0) {
      throw new Error('ScriptUI Window: type must be "dialog", "palette" or ' +
        '"window", got "' + windowType + '"');
    }
    this.text = (title === undefined || title === null) ? '' : String(title);
    if (!this.name) this.name = this.text || 'Window';
    this.shown = false;
    this.closed = false;
    registry.windows.push(this);
    registry.all.push(this);
    note('scriptui.window.create', { windowType: this.windowType, title: this.text });
  }
  Window.prototype = Object.create(Control.prototype);
  Window.prototype.constructor = Window;
  Window.prototype.show = function () {
    // State only — the host renders the declarative tree.
    this.shown = true;
    this.closed = false;
    note('scriptui.window.show', { title: this.text });
    return this;
  };
  Window.prototype.close = function (result) {
    this.shown = false;
    this.closed = true;
    this.closeResult = (result === undefined ? null : result);
    note('scriptui.window.close', { title: this.text, result: this.closeResult });
    return true;
  };
  Window.prototype.center = function () {
    note('scriptui.window.center', { title: this.text });
    return this;
  };
  Window.prototype.layout = { resize: function () { /* host layout */ } };

  // In AE a dockable Panel is handed to the script by the host; here it is
  // constructible so panels can be declared and tested the same way.
  function Panel(title, bounds, props) {
    Control.call(this, 'panel', bounds, title, props);
    this.text = (title === undefined || title === null) ? '' : String(title);
    if (!this.name) this.name = this.text || 'Panel';
    this.shown = false;
    registry.panels.push(this);
    registry.all.push(this);
    note('scriptui.panel.create', { title: this.text });
  }
  Panel.prototype = Object.create(Control.prototype);
  Panel.prototype.constructor = Panel;
  Panel.prototype.show = function () {
    this.shown = true;
    note('scriptui.panel.show', { title: this.text });
    return this;
  };
  Panel.prototype.close = function () {
    this.shown = false;
    note('scriptui.panel.close', { title: this.text });
    return true;
  };
  Panel.prototype.layout = { resize: function () { /* host layout */ } };

  global.Window = Window;
  global.Panel = Panel;
  global.__aeScriptUI = registry;

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { Window: Window, Panel: Panel, __aeScriptUI: registry };
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
