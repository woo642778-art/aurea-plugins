/*
 * ae_dom.js — After Effects ExtendScript DOM compatibility layer (slice B).
 *
 * Pure JavaScript: runs unchanged in QuickJS (editor host) and Node (tests).
 * No Node APIs, no DOM, no rendering. This file models the AE scripting DOM
 * (app / project / items / layers / properties / effects / masks / text)
 * closely enough that ordinary .jsx automation scripts run against it.
 *
 * Host bridge
 * -----------
 * If the host injects a global function
 *
 *     __aeHostCall(name, jsonString) -> any (synchronous)
 *
 * every model mutation is delegated to it (name is a dotted event such as
 * "project.addItem", "layer.add", "property.setValueAtTime", "effect.add",
 * "undo.begin"; jsonString is JSON.stringify(detail)). The in-memory model
 * is still maintained as a synchronous shadow so script reads (property
 * values, keyframes, numItems, ...) work exactly like AE's synchronous DOM;
 * the host remains authoritative for rendering/persistence. If the host
 * returns an object/stringified object with an `error` field, or throws,
 * the error is recorded in the change log and re-thrown to the script.
 *
 * Without __aeHostCall the layer is a pure in-memory model and every
 * mutation is appended to `app.changeLog` (alias `app.__changeLog`):
 * entries are {seq, type, undoGroup, ...detail}.
 *
 * Effects
 * -------
 * effects.addProperty(matchName) records the original AE matchName for
 * identification/reporting only (식별·리포트 전용, 대체 적용 없음): it is
 * kept on the effect and in the change-log / host-call detail, and no
 * substitute effect is applied in its place. Parameters are accepted
 * permissively by name/matchName (see PropertyGroup.prototype.property).
 *
 * Deliberate stubs / policy
 * -------------------------
 * - $.evalFile(file): STUB. Throws; the host must load/evaluate files.
 * - system.callSystem(cmd): REJECTED by policy. Recorded in the change log
 *   (type "system.callSystem.rejected") and system.__rejectedCalls, then
 *   throws. Scripts must never shell out through this layer.
 * - File/Folder: minimal in-memory filesystem only (see below). Nothing
 *   touches the real disk; the host decides if/when to persist.
 * - alert/confirm/writeLn: non-blocking; recorded in app.__alerts /
 *   app.__output. confirm() returns globalThis.__aeConfirmResponse if the
 *   host/test set it, otherwise true.
 *
 * Indexing follows AE: items, layers, properties and keyframes are
 * 1-based in item(i) / layer(i) / property(i) / keyTime(i) / keyValue(i).
 * New layers are inserted at the top of the stack (index 1), like AE.
 */
(function (global) {
  'use strict';

  /* ---------------------------------------------------------------- state */

  var state = null;

  function freshState() {
    return {
      seq: 0,
      idSeq: 0,
      changeLog: [],
      alerts: [],
      output: [],
      rejectedCalls: [],
      undoStack: [],
      fs: Object.create(null), // normalized path -> {type:'file'|'folder', content}
    };
  }
  state = freshState();
  state.fs['/'] = { type: 'folder', content: '' };
  state.fs['/tmp'] = { type: 'folder', content: '' };

  function nextId(prefix) {
    state.idSeq += 1;
    return prefix + '-' + state.idSeq;
  }

  function cloneValue(v) {
    if (Array.isArray(v)) return v.slice();
    return v;
  }

  function serializeValue(v) {
    if (v instanceof TextDocument) {
      return {
        __type: 'TextDocument', text: v.text, fontSize: v.fontSize,
        font: v.font, fillColor: cloneValue(v.fillColor),
        justification: v.justification,
      };
    }
    if (Array.isArray(v)) return v.slice();
    if (v && typeof v === 'object') {
      try { return JSON.parse(JSON.stringify(v)); } catch (e) { return String(v); }
    }
    return v;
  }

  /* ------------------------------------------------------- log + host bridge */

  function currentUndoGroup() {
    return state.undoStack.length ? state.undoStack[state.undoStack.length - 1] : null;
  }

  // Record a change; optionally delegate it to the host bridge.
  function emit(type, detail, delegate) {
    state.seq += 1;
    var entry = { seq: state.seq, type: type, undoGroup: currentUndoGroup() };
    if (detail) {
      for (var k in detail) {
        if (Object.prototype.hasOwnProperty.call(detail, k)) entry[k] = detail[k];
      }
    }
    state.changeLog.push(entry);

    if (delegate && typeof global.__aeHostCall === 'function') {
      var payload = {};
      for (var k2 in entry) {
        if (Object.prototype.hasOwnProperty.call(entry, k2)) payload[k2] = entry[k2];
      }
      var result;
      try {
        result = global.__aeHostCall(type, JSON.stringify(payload));
      } catch (err) {
        state.seq += 1;
        state.changeLog.push({
          seq: state.seq, type: 'host.error', undoGroup: currentUndoGroup(),
          forType: type, message: String(err && err.message ? err.message : err),
        });
        throw err;
      }
      var parsed = result;
      if (typeof result === 'string') {
        try { parsed = JSON.parse(result); } catch (e) { parsed = null; }
      }
      if (parsed && typeof parsed === 'object' && parsed.error) {
        throw new Error('__aeHostCall(' + type + ') failed: ' + parsed.error);
      }
      entry.hostResult = (parsed === undefined ? null : parsed);
    }
    return entry;
  }

  function logOnly(type, detail) { return emit(type, detail, false); }

  /* ------------------------------------------------------------ TextDocument */

  function TextDocument(text) {
    this.text = (text === undefined || text === null) ? '' : String(text);
    this.fontSize = 36;
    this.font = 'ArialMT';
    this.fillColor = [1, 1, 1];
    this.strokeColor = [0, 0, 0];
    this.applyFill = true;
    this.applyStroke = false;
    this.justification = 'left'; // ParagraphJustification stand-in (string)
    this.tracking = 0;
    this.leading = 0;
  }
  TextDocument.prototype.toString = function () { return this.text; };

  /* ---------------------------------------------------------------- Property */

  function Property(name, matchName, defaultValue, parentProperty, opts) {
    opts = opts || {};
    this.__id = nextId('prop');
    this.name = name;
    this.matchName = matchName || name;
    this.parentProperty = parentProperty || null;
    this.propertyType = 'Property'; // AE PropertyType.PROPERTY stand-in
    this.canSetExpression = opts.canSetExpression !== false;
    this.isText = !!opts.isText;
    this._value = this._coerce(defaultValue);
    this._keys = []; // [{time, value}] sorted by time
    this._expression = '';
    this.expressionEnabled = false;
  }

  Property.prototype._coerce = function (v) {
    if (this.isText) {
      if (v instanceof TextDocument) return v;
      if (v && typeof v === 'object' && typeof v.text === 'string') {
        var doc = new TextDocument(v.text);
        if (v.fontSize !== undefined) doc.fontSize = v.fontSize;
        if (v.font !== undefined) doc.font = v.font;
        if (v.fillColor !== undefined) doc.fillColor = cloneValue(v.fillColor);
        return doc;
      }
      return new TextDocument(v === undefined ? '' : v);
    }
    return cloneValue(v);
  };

  Object.defineProperty(Property.prototype, 'value', {
    get: function () { return cloneValue(this._value); },
    set: function (v) { this.setValue(v); },
  });

  Object.defineProperty(Property.prototype, 'numKeys', {
    get: function () { return this._keys.length; },
  });

  Object.defineProperty(Property.prototype, 'expression', {
    get: function () { return this._expression; },
    set: function (expr) {
      var next = (expr === undefined || expr === null) ? '' : String(expr);
      if (next === this._expression) return;
      this._expression = next;
      this.expressionEnabled = next.length > 0;
      emit('property.expression.set', {
        propertyId: this.__id, property: this.name, matchName: this.matchName,
        expression: next,
      }, true);
    },
  });

  Property.prototype.setValue = function (v) {
    this._value = this._coerce(v);
    emit('property.setValue', {
      propertyId: this.__id, property: this.name, matchName: this.matchName,
      value: serializeValue(this._value),
    }, true);
  };

  Property.prototype.setValueAtTime = function (time, v) {
    var t = Number(time);
    var value = this._coerce(v);
    var found = -1;
    for (var i = 0; i < this._keys.length; i++) {
      if (Math.abs(this._keys[i].time - t) < 1e-9) { found = i; break; }
    }
    if (found >= 0) this._keys[found].value = value;
    else {
      this._keys.push({ time: t, value: value });
      this._keys.sort(function (a, b) { return a.time - b.time; });
    }
    // AE: keyframed property's .value reflects the value at comp time;
    // the shadow keeps the most recently set key value as a simple proxy.
    this._value = cloneValue(value);
    emit('property.setValueAtTime', {
      propertyId: this.__id, property: this.name, matchName: this.matchName,
      time: t, value: serializeValue(value),
    }, true);
  };

  Property.prototype.setValuesAtTimes = function (times, values) {
    if (!Array.isArray(times) || !Array.isArray(values) || times.length !== values.length) {
      throw new Error('setValuesAtTimes: times and values must be equal-length arrays');
    }
    for (var i = 0; i < times.length; i++) this.setValueAtTime(times[i], values[i]);
  };

  Property.prototype.setValueAtKey = function (keyIndex, v) {
    this.setValueAtTime(this.keyTime(keyIndex), v);
  };

  function checkKeyIndex(prop, i) {
    if (typeof i !== 'number' || i < 1 || i > prop._keys.length) {
      throw new Error(prop.name + ': key index ' + i + ' out of range (numKeys=' +
        prop._keys.length + ', keyframes are 1-based)');
    }
    return prop._keys[i - 1];
  }

  Property.prototype.keyTime = function (i) { return checkKeyIndex(this, i).time; };
  Property.prototype.keyValue = function (i) {
    return cloneValue(checkKeyIndex(this, i).value);
  };
  Property.prototype.keyIndex = function (time) {
    var best = 0, bestDist = Infinity;
    for (var i = 0; i < this._keys.length; i++) {
      var d = Math.abs(this._keys[i].time - Number(time));
      if (d < bestDist) { bestDist = d; best = i + 1; }
    }
    return best;
  };
  Property.prototype.removeKey = function (i) {
    checkKeyIndex(this, i);
    var removed = this._keys.splice(i - 1, 1)[0];
    emit('property.removeKey', {
      propertyId: this.__id, property: this.name, matchName: this.matchName,
      time: removed.time,
    }, true);
  };

  // Linear interpolation between keyframes (numeric / numeric-array values).
  Property.prototype.valueAtTime = function (time, preExpression) {
    void preExpression; // expressions are stored, not evaluated, by this layer
    var t = Number(time);
    if (!this._keys.length) return cloneValue(this._value);
    if (t <= this._keys[0].time) return cloneValue(this._keys[0].value);
    var last = this._keys[this._keys.length - 1];
    if (t >= last.time) return cloneValue(last.value);
    for (var i = 0; i < this._keys.length - 1; i++) {
      var a = this._keys[i], b = this._keys[i + 1];
      if (t >= a.time && t <= b.time) {
        var f = (b.time === a.time) ? 0 : (t - a.time) / (b.time - a.time);
        if (typeof a.value === 'number' && typeof b.value === 'number') {
          return a.value + (b.value - a.value) * f;
        }
        if (Array.isArray(a.value) && Array.isArray(b.value)) {
          return a.value.map(function (av, j) {
            var bv = (typeof b.value[j] === 'number') ? b.value[j] : av;
            return av + (bv - av) * f;
          });
        }
        return cloneValue(a.value); // hold for non-numeric values
      }
    }
    return cloneValue(this._value);
  };

  Property.prototype.property = function () { return null; }; // leaf
  Property.prototype.remove = function () {
    if (this.parentProperty && this.parentProperty._children) {
      var idx = this.parentProperty._children.indexOf(this);
      if (idx >= 0) this.parentProperty._children.splice(idx, 1);
    }
    emit('property.remove', {
      propertyId: this.__id, property: this.name, matchName: this.matchName,
    }, true);
  };

  /* ----------------------------------------------------------- PropertyGroup */

  // kind: group | transform | effects | effect | masks | mask | text | contents
  function PropertyGroup(name, matchName, parentProperty, kind) {
    this.__id = nextId('group');
    this.name = name;
    this.matchName = matchName || name;
    this.parentProperty = parentProperty || null;
    this.propertyType = 'PropertyGroup';
    this._kind = kind || 'group';
    this._children = [];
    this.canAddProperty = (this._kind === 'effects' || this._kind === 'masks' ||
      this._kind === 'contents' || this._kind === 'group' || this._kind === 'effect');
  }

  Object.defineProperty(PropertyGroup.prototype, 'numProperties', {
    get: function () { return this._children.length; },
  });

  PropertyGroup.prototype._addChild = function (child) {
    child.parentProperty = this;
    this._children.push(child);
    return child;
  };

  PropertyGroup.prototype._findChild = function (nameOrIndex) {
    if (typeof nameOrIndex === 'number') {
      return this._children[nameOrIndex - 1] || null; // 1-based, like AE
    }
    var needle = String(nameOrIndex).toLowerCase();
    for (var i = 0; i < this._children.length; i++) {
      var c = this._children[i];
      if (c.name.toLowerCase() === needle || c.matchName.toLowerCase() === needle) return c;
    }
    return null;
  };

  PropertyGroup.prototype.property = function (nameOrIndex) {
    var found = this._findChild(nameOrIndex);
    if (found) return found;
    if (this._kind === 'effect' && typeof nameOrIndex === 'string') {
      // The memory model is permissive: an unknown parameter name
      // materializes as a generic numeric Property so scripts that set
      // parameters by name/matchName keep running.
      return this._addChild(new Property(nameOrIndex, nameOrIndex, 0, this));
    }
    return null;
  };

  PropertyGroup.prototype.addProperty = function (matchName) {
    if (this._kind === 'effects') return addEffect(this, matchName);
    if (this._kind === 'masks') return addMask(this, matchName);
    if (this._kind === 'contents') return addShapeGroup(this, matchName);
    if (this._kind === 'effect') {
      var param = this._addChild(new Property(matchName, matchName, 0, this));
      emit('effect.addProperty', {
        effect: this.name, effectMatchName: this.matchName, property: matchName,
      }, true);
      return param;
    }
    var group = this._addChild(new PropertyGroup(matchName, matchName, this, 'group'));
    emit('propertyGroup.addProperty', {
      group: this.name, groupMatchName: this.matchName, property: matchName,
    }, true);
    return group;
  };

  PropertyGroup.prototype.remove = function () {
    if (this.parentProperty && this.parentProperty._children) {
      var idx = this.parentProperty._children.indexOf(this);
      if (idx >= 0) this.parentProperty._children.splice(idx, 1);
    }
    emit('propertyGroup.remove', {
      groupId: this.__id, group: this.name, matchName: this.matchName,
    }, true);
  };

  function addEffect(effectsGroup, matchName) {
    // matchName is recorded for identification/reporting only; no
    // substitute effect is applied.
    var effect = new PropertyGroup(matchName, matchName, effectsGroup, 'effect');
    effect.enabled = true;
    effectsGroup._addChild(effect);
    emit('effect.add', {
      matchName: matchName, // original AE matchName, always recorded
      name: matchName,
      layer: effectsGroup.parentProperty ? effectsGroup.parentProperty.name : null,
    }, true);
    return effect;
  }

  function addMask(masksGroup, matchName) {
    var mask = new PropertyGroup(
      'Mask ' + (masksGroup._children.length + 1), matchName, masksGroup, 'mask');
    mask.maskMode = 'add'; // MaskMode stand-in (string)
    mask.inverted = false;
    mask._addChild(new Property('Mask Path', 'ADBE Mask Shape', null, mask));
    mask._addChild(new Property('Mask Feather', 'ADBE Mask Feather', [0, 0], mask));
    mask._addChild(new Property('Mask Opacity', 'ADBE Mask Opacity', 100, mask));
    mask._addChild(new Property('Mask Expansion', 'ADBE Mask Offset', 0, mask));
    // Convenience shortcuts mirroring AE's MaskPropertyGroup accessors.
    mask.maskPath = mask._children[0];
    mask.maskFeather = mask._children[1];
    mask.maskOpacity = mask._children[2];
    mask.maskExpansion = mask._children[3];
    masksGroup._addChild(mask);
    emit('mask.add', {
      matchName: matchName, name: mask.name,
      layer: masksGroup.parentProperty ? masksGroup.parentProperty.name : null,
    }, true);
    return mask;
  }

  function addShapeGroup(contentsGroup, matchName) {
    var group = new PropertyGroup(matchName, matchName, contentsGroup, 'contents');
    contentsGroup._addChild(group);
    emit('shape.addProperty', { matchName: matchName }, true);
    return group;
  }

  /* ------------------------------------------------------------------- Layer */

  function Layer(comp, name, kind) {
    this.__id = nextId('layer');
    this._name = name;
    this.kind = kind; // solid|text|null|shape|camera|light|footage|comp
    this.containingComp = comp;
    this.enabled = true;
    this.solo = false;
    this.shy = false;
    this.locked = false;
    this.startTime = 0;
    this.inPoint = 0;
    this.outPoint = comp ? comp.duration : 0;
    this.parent = null;
    this.source = null;
    this.width = comp ? comp.width : 0;
    this.height = comp ? comp.height : 0;

    var cx = comp ? comp.width / 2 : 0;
    var cy = comp ? comp.height / 2 : 0;
    var transform = new PropertyGroup('Transform', 'ADBE Transform Group', this, 'transform');
    transform._addChild(new Property('Anchor Point', 'ADBE Anchor Point', [0, 0], transform));
    transform._addChild(new Property('Position', 'ADBE Position', [cx, cy], transform));
    transform._addChild(new Property('Scale', 'ADBE Scale', [100, 100], transform));
    transform._addChild(new Property('Rotation', 'ADBE Rotate Z', 0, transform));
    transform._addChild(new Property('Opacity', 'ADBE Opacity', 100, transform));
    transform.anchorPoint = transform._children[0];
    transform.position = transform._children[1];
    transform.scale = transform._children[2];
    transform.rotation = transform._children[3];
    transform.opacity = transform._children[4];
    this.transform = transform;

    this.effects = new PropertyGroup('Effects', 'ADBE Effect Parade', this, 'effects');
    this.masks = new PropertyGroup('Masks', 'ADBE Mask Parade', this, 'masks');
    this._topGroups = [transform, this.effects, this.masks];

    if (kind === 'text') {
      var textGroup = new PropertyGroup('Text', 'ADBE Text Properties', this, 'text');
      var sourceText = new Property(
        'Source Text', 'ADBE Text Document', new TextDocument(name), textGroup,
        { isText: true });
      textGroup._addChild(sourceText);
      textGroup.sourceText = sourceText;
      this.text = textGroup;
      this._topGroups.push(textGroup);
    }
    if (kind === 'shape') {
      this.contents = new PropertyGroup('Contents', 'ADBE Root Vectors Group', this, 'contents');
      this._topGroups.push(this.contents);
    }
    if (kind === 'camera') {
      var cam = new PropertyGroup('Camera Options', 'ADBE Camera Options Group', this, 'group');
      cam._addChild(new Property('Zoom', 'ADBE Camera Zoom', 1000, cam));
      cam.zoom = cam._children[0];
      this.cameraOption = cam;
      this._topGroups.push(cam);
    }
  }

  Object.defineProperty(Layer.prototype, 'name', {
    get: function () { return this._name; },
    set: function (v) {
      var next = String(v);
      if (next === this._name) return;
      var prev = this._name;
      this._name = next;
      emit('layer.rename', { layerId: this.__id, from: prev, to: next }, true);
    },
  });

  Object.defineProperty(Layer.prototype, 'index', {
    get: function () {
      if (!this.containingComp) return 0;
      var idx = this.containingComp.layers._items.indexOf(this);
      return idx < 0 ? 0 : idx + 1; // 1-based, top layer is 1
    },
  });

  // AE shortcut accessors: layer.position / .scale / .rotation / .opacity
  ['anchorPoint', 'position', 'scale', 'rotation', 'opacity'].forEach(function (key) {
    Object.defineProperty(Layer.prototype, key, {
      get: function () { return this.transform[key]; },
    });
  });
  Object.defineProperty(Layer.prototype, 'sourceText', {
    get: function () { return this.text ? this.text.sourceText : null; },
  });

  // layer.property("Transform" | "Effects" | "Position" | "ADBE Position" | 1)
  Layer.prototype.property = function (nameOrIndex) {
    if (typeof nameOrIndex === 'number') {
      return this._topGroups[nameOrIndex - 1] || null;
    }
    var needle = String(nameOrIndex).toLowerCase();
    var i, g;
    for (i = 0; i < this._topGroups.length; i++) {
      g = this._topGroups[i];
      if (g.name.toLowerCase() === needle || g.matchName.toLowerCase() === needle) return g;
    }
    // Fall through to transform children and text sourceText, as scripts
    // commonly write layer.property("Position") / ("Source Text").
    var fromTransform = this.transform._findChild(nameOrIndex);
    if (fromTransform) return fromTransform;
    if (this.text) {
      var fromText = this.text._findChild(nameOrIndex);
      if (fromText) return fromText;
    }
    return null;
  };

  Layer.prototype.effect = function (nameOrIndex) {
    return this.effects._findChild(nameOrIndex);
  };
  Layer.prototype.mask = function (nameOrIndex) {
    return this.masks._findChild(nameOrIndex);
  };
  Layer.prototype.remove = function () {
    if (!this.containingComp) return;
    var items = this.containingComp.layers._items;
    var idx = items.indexOf(this);
    if (idx >= 0) items.splice(idx, 1);
    emit('layer.remove', { layerId: this.__id, name: this._name, kind: this.kind }, true);
  };

  /* -------------------------------------------------------- Layers collection */

  function LayerCollection(comp) {
    this._comp = comp;
    this._items = []; // index 0 == top layer (AE layer index 1)
  }
  Object.defineProperty(LayerCollection.prototype, 'numLayers', {
    get: function () { return this._items.length; },
  });
  LayerCollection.prototype.layer = function (nameOrIndex) {
    if (typeof nameOrIndex === 'number') return this._items[nameOrIndex - 1] || null;
    var needle = String(nameOrIndex).toLowerCase();
    for (var i = 0; i < this._items.length; i++) {
      if (this._items[i].name.toLowerCase() === needle) return this._items[i];
    }
    return null;
  };
  LayerCollection.prototype._insert = function (layer, detail) {
    this._items.unshift(layer); // AE inserts new layers at the top
    var entry = { layerId: layer.__id, name: layer.name, kind: layer.kind,
      comp: this._comp.name };
    if (detail) {
      for (var k in detail) {
        if (Object.prototype.hasOwnProperty.call(detail, k)) entry[k] = detail[k];
      }
    }
    emit('layer.add', entry, true);
    return layer;
  };
  LayerCollection.prototype.addSolid = function (color, name, width, height, pixelAspect, duration) {
    var layer = new Layer(this._comp, name || 'Solid', 'solid');
    layer.width = (width === undefined ? this._comp.width : width);
    layer.height = (height === undefined ? this._comp.height : height);
    layer.solidColor = cloneValue(color || [0, 0, 0]);
    if (duration !== undefined) layer.outPoint = duration;
    return this._insert(layer, {
      color: cloneValue(layer.solidColor), width: layer.width, height: layer.height,
      pixelAspect: pixelAspect || 1,
    });
  };
  LayerCollection.prototype.addText = function (sourceText) {
    var text = '';
    if (typeof sourceText === 'string') text = sourceText;
    else if (sourceText instanceof TextDocument) text = sourceText.text;
    var layer = new Layer(this._comp, text || 'Text', 'text');
    if (sourceText instanceof TextDocument) {
      layer.text.sourceText._value = sourceText;
    } else if (text) {
      layer.text.sourceText._value = new TextDocument(text);
    }
    return this._insert(layer, { text: layer.text.sourceText.value.text });
  };
  LayerCollection.prototype.addNull = function (duration) {
    var n = this._items.filter(function (l) { return l.kind === 'null'; }).length + 1;
    var layer = new Layer(this._comp, 'Null ' + n, 'null');
    if (duration !== undefined) layer.outPoint = duration;
    return this._insert(layer, {});
  };
  LayerCollection.prototype.addShape = function () {
    var n = this._items.filter(function (l) { return l.kind === 'shape'; }).length + 1;
    return this._insert(new Layer(this._comp, 'Shape Layer ' + n, 'shape'), {});
  };
  LayerCollection.prototype.addCamera = function (name, centerPoint) {
    var layer = new Layer(this._comp, name || 'Camera 1', 'camera');
    if (Array.isArray(centerPoint)) layer.transform.position._value = centerPoint.slice();
    return this._insert(layer, { centerPoint: cloneValue(centerPoint || null) });
  };
  LayerCollection.prototype.addLight = function (name, centerPoint) {
    var layer = new Layer(this._comp, name || 'Light 1', 'light');
    if (Array.isArray(centerPoint)) layer.transform.position._value = centerPoint.slice();
    return this._insert(layer, { centerPoint: cloneValue(centerPoint || null) });
  };
  LayerCollection.prototype.add = function (item, duration) {
    var kind = (item && item.typeName === 'Composition') ? 'comp' : 'footage';
    var layer = new Layer(this._comp, item ? item.name : 'Layer', kind);
    layer.source = item || null;
    if (item) { layer.width = item.width || layer.width; layer.height = item.height || layer.height; }
    if (duration !== undefined) layer.outPoint = duration;
    return this._insert(layer, { source: item ? item.name : null });
  };

  /* ------------------------------------------------------------------- Items */

  function Item(name, typeName) {
    this.__id = nextId('item');
    this._name = name;
    this.typeName = typeName;
    this.parentFolder = null;
    this.comment = '';
    this.selected = false;
  }
  Object.defineProperty(Item.prototype, 'name', {
    get: function () { return this._name; },
    set: function (v) {
      var next = String(v);
      if (next === this._name) return;
      var prev = this._name;
      this._name = next;
      emit('item.rename', { itemId: this.__id, from: prev, to: next }, true);
    },
  });

  function CompItem(name, width, height, pixelAspect, duration, frameRate) {
    Item.call(this, name || 'Comp', 'Composition');
    this.width = (width === undefined ? 1920 : width);
    this.height = (height === undefined ? 1080 : height);
    this.pixelAspect = (pixelAspect === undefined ? 1 : pixelAspect);
    this.duration = (duration === undefined ? 10 : duration);
    this.frameRate = (frameRate === undefined ? 30 : frameRate);
    this.bgColor = [0, 0, 0];
    this.time = 0;
    this.workAreaStart = 0;
    this.workAreaDuration = this.duration;
    this.layers = new LayerCollection(this);
  }
  CompItem.prototype = Object.create(Item.prototype);
  CompItem.prototype.constructor = CompItem;
  Object.defineProperty(CompItem.prototype, 'numLayers', {
    get: function () { return this.layers.numLayers; },
  });
  CompItem.prototype.layer = function (nameOrIndex) {
    return this.layers.layer(nameOrIndex);
  };
  CompItem.prototype.openInViewer = function () {
    if (app && app.project) app.project._setActiveItem(this, 'openInViewer');
    return this;
  };

  function FolderItem(name) {
    Item.call(this, name || 'Folder', 'Folder');
  }
  FolderItem.prototype = Object.create(Item.prototype);
  FolderItem.prototype.constructor = FolderItem;
  Object.defineProperty(FolderItem.prototype, 'numItems', {
    get: function () {
      if (!app || !app.project) return 0;
      var self = this;
      return app.project._items.filter(function (i) {
        return i.parentFolder === self;
      }).length;
    },
  });
  FolderItem.prototype.item = function (index) {
    if (!app || !app.project) return null;
    var self = this;
    var children = app.project._items.filter(function (i) {
      return i.parentFolder === self;
    });
    return children[index - 1] || null;
  };

  function FootageItem(name, spec) {
    spec = spec || {};
    Item.call(this, name || 'Footage', 'Footage');
    this.width = spec.width || 0;
    this.height = spec.height || 0;
    this.duration = spec.duration || 0;
    this.frameRate = spec.frameRate || 0;
    this.hasVideo = spec.hasVideo !== false;
    this.hasAudio = !!spec.hasAudio;
    this.mainSource = { file: spec.file || null };
  }
  FootageItem.prototype = Object.create(Item.prototype);
  FootageItem.prototype.constructor = FootageItem;

  /* ----------------------------------------------------------------- Project */

  function Project() {
    this._items = [];
    this.activeItem = null;
    this.file = null;
    var project = this;
    this.items = {
      get numItems() { return project._items.length; },
      item: function (i) { return project.item(i); },
      addComp: function (name, width, height, pixelAspect, duration, frameRate) {
        return project.addItem(new CompItem(name, width, height, pixelAspect, duration, frameRate));
      },
      addFolder: function (name) {
        return project.addItem(new FolderItem(name));
      },
    };
  }
  Object.defineProperty(Project.prototype, 'numItems', {
    get: function () { return this._items.length; },
  });
  Project.prototype.item = function (nameOrIndex) {
    if (typeof nameOrIndex === 'number') return this._items[nameOrIndex - 1] || null;
    var needle = String(nameOrIndex).toLowerCase();
    for (var i = 0; i < this._items.length; i++) {
      if (this._items[i].name.toLowerCase() === needle) return this._items[i];
    }
    return null;
  };
  // Accepts an Item instance or a spec object
  // {type:'comp'|'folder'|'footage', name, width, height, duration, frameRate, ...}.
  Project.prototype.addItem = function (itemOrSpec) {
    var item = itemOrSpec;
    if (!(item instanceof Item)) {
      var spec = itemOrSpec || {};
      if (spec.type === 'folder') item = new FolderItem(spec.name);
      else if (spec.type === 'footage') item = new FootageItem(spec.name, spec);
      else {
        item = new CompItem(spec.name, spec.width, spec.height,
          spec.pixelAspect, spec.duration, spec.frameRate);
      }
      if (spec.parentFolder) item.parentFolder = spec.parentFolder;
    }
    this._items.push(item);
    emit('project.addItem', {
      itemId: item.__id, name: item.name, typeName: item.typeName,
      width: item.width || null, height: item.height || null,
      duration: (item.duration === undefined ? null : item.duration),
      frameRate: (item.frameRate === undefined ? null : item.frameRate),
    }, true);
    if (item instanceof CompItem && !this.activeItem) {
      this._setActiveItem(item, 'firstComp');
    }
    return item;
  };
  Project.prototype._setActiveItem = function (item, via) {
    this.activeItem = item;
    emit('project.activeItem.set', {
      name: item ? item.name : null, via: via || 'script',
    }, true);
  };
  Project.prototype.importFile = function (options) {
    var file = options && options.file ? options.file : null;
    var name = file ? file.name : 'Imported Footage';
    var item = new FootageItem(name, { file: file });
    this._items.push(item);
    emit('project.importFile', {
      itemId: item.__id, name: name, path: file ? file.fsName : null,
    }, true);
    return item;
  };
  Object.defineProperty(Project.prototype, 'selection', {
    get: function () { return this.activeItem ? [this.activeItem] : []; },
  });
  Project.prototype.save = function (file) {
    // Memory model only: serialize a summary into the in-memory FS.
    var summary = {
      items: this._items.map(function (i) {
        return { name: i.name, typeName: i.typeName };
      }),
    };
    if (file) {
      file.open('w');
      file.write(JSON.stringify(summary));
      file.close();
      this.file = file;
    }
    emit('project.save', { path: file ? file.fsName : null }, true);
  };

  function ImportOptions(file) { this.file = file || null; }

  /* ------------------------------------------------------- File / Folder (FS) */
  // Minimal in-memory filesystem. Paths are normalized POSIX-style strings.
  // Nothing here reads or writes the real disk.

  function normalizePath(p) {
    var s = String(p === undefined || p === null ? '' : p).replace(/\\/g, '/');
    var absolute = s.charAt(0) === '/';
    var parts = s.split('/');
    var out = [];
    for (var i = 0; i < parts.length; i++) {
      var part = parts[i];
      if (!part || part === '.') continue;
      if (part === '..') { out.pop(); continue; }
      out.push(part);
    }
    var joined = out.join('/');
    if (absolute) return '/' + joined;
    return joined || '.';
  }
  function baseName(p) {
    var n = normalizePath(p);
    if (n === '/') return '/';
    var idx = n.lastIndexOf('/');
    return idx >= 0 ? n.slice(idx + 1) : n;
  }
  function parentPath(p) {
    var n = normalizePath(p);
    var idx = n.lastIndexOf('/');
    if (idx < 0) return '.';
    if (idx === 0) return '/';
    return n.slice(0, idx);
  }
  function ensureFolders(path) {
    var n = normalizePath(path);
    var parts = n.split('/').filter(Boolean);
    var cur = n.charAt(0) === '/' ? '' : '.';
    for (var i = 0; i < parts.length; i++) {
      cur = (cur === '' ? '/' : cur + '/') + parts[i];
      if (!state.fs[cur]) state.fs[cur] = { type: 'folder', content: '' };
    }
  }

  function File(path) {
    this.fsName = normalizePath(path);
    this.name = baseName(path);
    this.encoding = 'UTF-8';
    this._open = false;
    this._mode = null;
    this._pos = 0;
  }
  Object.defineProperty(File.prototype, 'exists', {
    get: function () {
      var e = state.fs[this.fsName];
      return !!e && e.type === 'file';
    },
  });
  Object.defineProperty(File.prototype, 'length', {
    get: function () {
      var e = state.fs[this.fsName];
      return (e && e.type === 'file') ? e.content.length : 0;
    },
  });
  Object.defineProperty(File.prototype, 'parent', {
    get: function () { return new Folder(parentPath(this.fsName)); },
  });
  Object.defineProperty(File.prototype, 'eof', {
    get: function () { return this._pos >= this.length; },
  });
  File.prototype.open = function (mode) {
    mode = mode || 'r';
    if (mode === 'w') {
      ensureFolders(parentPath(this.fsName));
      state.fs[this.fsName] = { type: 'file', content: '' };
      this._pos = 0;
    } else if (mode === 'a' || mode === 'e') {
      ensureFolders(parentPath(this.fsName));
      if (!this.exists) state.fs[this.fsName] = { type: 'file', content: '' };
      this._pos = this.length;
    } else if (mode === 'r') {
      if (!this.exists) return false;
      this._pos = 0;
    } else {
      throw new Error('File.open: unsupported mode "' + mode + '" (use r/w/a/e)');
    }
    this._open = true;
    this._mode = mode;
    return true;
  };
  File.prototype.read = function (chars) {
    if (!this.exists) return '';
    var content = state.fs[this.fsName].content;
    var slice = (chars === undefined)
      ? content.slice(this._pos)
      : content.slice(this._pos, this._pos + chars);
    this._pos += slice.length;
    return slice;
  };
  File.prototype.readln = function () {
    if (!this.exists) return '';
    var content = state.fs[this.fsName].content;
    var nl = content.indexOf('\n', this._pos);
    var line = (nl < 0) ? content.slice(this._pos) : content.slice(this._pos, nl);
    this._pos = (nl < 0) ? content.length : nl + 1;
    return line;
  };
  File.prototype.write = function (text) {
    if (!this._open) this.open('a');
    ensureFolders(parentPath(this.fsName));
    if (!state.fs[this.fsName]) state.fs[this.fsName] = { type: 'file', content: '' };
    var s = String(text);
    var entry = state.fs[this.fsName];
    entry.content = entry.content.slice(0, this._pos) + s +
      entry.content.slice(this._pos + s.length);
    this._pos += s.length;
    logOnly('file.write', { path: this.fsName, length: s.length });
    return true;
  };
  File.prototype.writeln = function (text) {
    return this.write(String(text === undefined ? '' : text) + '\n');
  };
  File.prototype.close = function () { this._open = false; return true; };
  File.prototype.remove = function () {
    if (!this.exists) return false;
    delete state.fs[this.fsName];
    logOnly('file.remove', { path: this.fsName });
    return true;
  };
  File.prototype.toString = function () { return this.fsName; };
  // Dialogs are host UI: stubbed to null, explicitly recorded.
  File.openDialog = function (prompt) {
    logOnly('file.openDialog.stub', { prompt: prompt || null });
    return null;
  };
  File.saveDialog = function (prompt) {
    logOnly('file.saveDialog.stub', { prompt: prompt || null });
    return null;
  };
  File.encode = function (s) { return encodeURIComponent(String(s)); };
  File.decode = function (s) { return decodeURIComponent(String(s)); };

  function Folder(path) {
    this.fsName = normalizePath(path);
    this.name = baseName(path);
  }
  Object.defineProperty(Folder.prototype, 'exists', {
    get: function () {
      var e = state.fs[this.fsName];
      return !!e && e.type === 'folder';
    },
  });
  Object.defineProperty(Folder.prototype, 'parent', {
    get: function () { return new Folder(parentPath(this.fsName)); },
  });
  Folder.prototype.create = function () {
    if (this.exists) return true;
    ensureFolders(this.fsName);
    logOnly('folder.create', { path: this.fsName });
    return true;
  };
  Folder.prototype.getFiles = function (mask) {
    var prefix = this.fsName === '/' ? '/' : this.fsName + '/';
    var results = [];
    for (var path in state.fs) {
      if (!Object.prototype.hasOwnProperty.call(state.fs, path)) continue;
      if (path === this.fsName || path.indexOf(prefix) !== 0) continue;
      var rest = path.slice(prefix.length);
      if (!rest || rest.indexOf('/') >= 0) continue; // direct children only
      if (mask && typeof mask === 'string' && mask !== '*') {
        var pattern = new RegExp('^' + mask.replace(/[.+^${}()|[\]\\]/g, '\\$&')
          .replace(/\*/g, '.*') + '$');
        if (!pattern.test(rest)) continue;
      }
      results.push(state.fs[path].type === 'folder' ? new Folder(path) : new File(path));
    }
    results.sort(function (a, b) { return a.name < b.name ? -1 : 1; });
    return results;
  };
  Folder.prototype.remove = function () {
    if (!this.exists) return false;
    delete state.fs[this.fsName];
    logOnly('folder.remove', { path: this.fsName });
    return true;
  };
  Folder.prototype.toString = function () { return this.fsName; };
  Folder.temp = new Folder('/tmp');
  Folder.myDocuments = new Folder('/documents');
  Folder.desktop = new Folder('/desktop');
  Folder.current = new Folder('/');

  /* ------------------------------------------------------- app / $ / system */

  var app = {
    version: '24.0.0 (aecompat)',
    buildName: 'aecompat-extendscript',
    language: 'en_US',
    project: new Project(),
    effects: [], // no effect list is provided by this layer
  };
  Object.defineProperty(app, 'changeLog', {
    get: function () { return state.changeLog; },
  });
  Object.defineProperty(app, '__changeLog', {
    get: function () { return state.changeLog; },
  });
  Object.defineProperty(app, '__alerts', {
    get: function () { return state.alerts; },
  });
  Object.defineProperty(app, '__output', {
    get: function () { return state.output; },
  });
  app.__log = function (type, detail) { return logOnly(type, detail); };
  app.beginUndoGroup = function (name) {
    state.undoStack.push(String(name || 'Script'));
    emit('undo.begin', { name: currentUndoGroup() }, true);
  };
  app.endUndoGroup = function () {
    if (!state.undoStack.length) {
      logOnly('undo.end.unmatched', {});
      return; // AE tolerates a stray endUndoGroup; we record and continue
    }
    var name = state.undoStack.pop();
    emit('undo.end', { name: name }, true);
  };
  // Test/host helper (not an AE API): reset model, log and in-memory FS.
  app.__reset = function () {
    state = freshState();
    state.fs['/'] = { type: 'folder', content: '' };
    state.fs['/tmp'] = { type: 'folder', content: '' };
    app.project = new Project();
  };

  function detectOS() {
    if (typeof process !== 'undefined' && process.platform) {
      return process.platform; // Node (tests)
    }
    return 'aecompat-host'; // QuickJS host may overwrite $.os
  }

  function alertFn(message, title) {
    var text = String(message === undefined ? '' : message);
    state.alerts.push(text);
    logOnly('alert', { message: text, title: title || null });
  }
  function confirmFn(message, title) {
    var text = String(message === undefined ? '' : message);
    var answer = (global.__aeConfirmResponse === undefined)
      ? true : !!global.__aeConfirmResponse;
    logOnly('confirm', { message: text, title: title || null, answer: answer });
    return answer;
  }
  function writeLnFn() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    var line = parts.join(' ');
    state.output.push(line);
    logOnly('writeLn', { message: line });
  }

  var dollar = {
    os: detectOS(),
    fileName: '', // host sets this to the running script's path
    version: 'aecompat-1.0',
    build: 'aecompat',
    locale: 'en_US',
    engineName: 'aecompat',
    global: global,
    writeln: writeLnFn,
    write: writeLnFn,
    sleep: function (ms) {
      // Non-blocking in the memory model; recorded so hosts can audit it.
      logOnly('$.sleep.stub', { ms: Number(ms) || 0 });
    },
    // STUB: evaluating arbitrary files is the host's job (it owns the real
    // filesystem and the security policy). Scripts must not rely on this.
    evalFile: function (file) {
      var path = file && file.fsName ? file.fsName : String(file);
      logOnly('$.evalFile.stub', { path: path });
      throw new Error('$.evalFile is a stub in aecompat: the host must load "' +
        path + '" itself');
    },
  };
  dollar.evalFile.__isStub = true;

  var system = {
    osName: detectOS(),
    userName: '',
    machineName: '',
    get currentTime() { return Date.now(); },
    // REJECTED by policy: never shell out from a script through this layer.
    callSystem: function (command) {
      var cmd = String(command === undefined ? '' : command);
      state.rejectedCalls.push({ command: cmd, at: Date.now() });
      logOnly('system.callSystem.rejected', { command: cmd });
      throw new Error('system.callSystem is rejected by aecompat policy: ' + cmd);
    },
  };
  Object.defineProperty(system, '__rejectedCalls', {
    get: function () { return state.rejectedCalls; },
  });

  /* ----------------------------------------------------------------- exports */

  global.app = app;
  global.$ = dollar;
  global.system = system;
  global.File = File;
  global.Folder = Folder;
  global.ImportOptions = ImportOptions;
  global.TextDocument = TextDocument;
  global.Property = Property;
  global.PropertyGroup = PropertyGroup;
  global.CompItem = CompItem;
  global.FolderItem = FolderItem;
  global.FootageItem = FootageItem;
  global.Layer = Layer;
  global.alert = alertFn;
  global.confirm = confirmFn;
  global.writeLn = writeLnFn;

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      app: app, $: dollar, system: system, File: File, Folder: Folder,
      ImportOptions: ImportOptions, TextDocument: TextDocument,
      Property: Property, PropertyGroup: PropertyGroup, CompItem: CompItem,
      FolderItem: FolderItem, FootageItem: FootageItem, Layer: Layer,
      alert: alertFn, confirm: confirmFn, writeLn: writeLnFn,
    };
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
