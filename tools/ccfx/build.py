#!/usr/bin/env python3
"""Generate, check and pack the CC-compatible effect plugins for AUREA.

    python3 tools/ccfx/build.py            # write cycore/src, check, pack into cycore/dist
    python3 tools/ccfx/build.py --no-glsl  # skip the offline glslang compile check

Each effect is described in tools/ccfx/fx_*.py. The script writes one plugin
folder per effect (plugin.json + .frag), checks it with tools/pack_plugin.py
(the app's manifest rules), compiles every pass with glslangValidator against
an emulated AUREA header, and packs a .aureaplugin.
"""
import argparse
import importlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))

import lib  # noqa: E402
import pack_plugin  # noqa: E402

VERSION = "2.0.0"
ASSETS = HERE / "assets"
BUNDLE_LIMIT = 95 * 1024 * 1024  # GitHub refuses files over 100 MB
SUITES = {
    "cycore": dict(
        modules=["fx_blur", "fx_color", "fx_distort", "fx_generate", "fx_perspective",
                 "fx_simulation", "fx_stylize", "fx_time", "fx_transition", "fx_utility"],
        id_prefix="community.ccfx.", out="cycore", cat_prefix="CC ", bundle="cycore-cc-all.zip",
        format=3.1, version="3.1.0",
        author="aurea-plugins (CC compatible, independent implementation)",
        notice_en=("Independent re-implementation of the After Effects effect \"{name}\" for AUREA. "
                   "Not affiliated with or endorsed by Cycore Systems, Boris FX or Adobe."),
        notice_pt=("Reimplementacao independente do efeito \"{name}\" do After Effects para o AUREA. "
                   "Sem vinculo com Cycore Systems, Boris FX ou Adobe.")),
    "continuum": dict(
        modules=["cx_lights", "cx_film", "cx_blur", "cx_trans"],
        id_prefix="community.cxfx.", out="continuum", cat_prefix="CX ", bundle="cx-all.zip",
        format=3.1, version="3.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Boris FX Continuum filter \"{orig}\" for AUREA, written from "
                   "scratch. Not affiliated with or endorsed by Boris FX."),
        notice_pt=("Equivalente independente do filtro \"{orig}\" do Boris FX Continuum para o AUREA, escrito do "
                   "zero. Sem vinculo com a Boris FX.")),
    "sapphire": dict(
        modules=["sx_light", "sx_style", "sx_distort", "sx_render"],
        id_prefix="community.sxfx.", out="sapphire", cat_prefix="SX ", bundle="sx-all.zip",
        format=3.1, version="3.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Boris FX Sapphire effect \"{orig}\" for AUREA, written from "
                   "scratch. Not affiliated with or endorsed by Boris FX."),
        notice_pt=("Equivalente independente do efeito \"{orig}\" do Boris FX Sapphire para o AUREA, escrito do "
                   "zero. Sem vinculo com a Boris FX.")),
    "redgiant": dict(
        modules=["gx_mb", "gx_tc", "gx_part", "gx_vfx", "gx_uni", "gx_uni2", "gx_unit"],
        id_prefix="community.gxfx.", out="redgiant", cat_prefix="GX ", bundle="gx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Red Giant tool \"{orig}\" for AUREA, written from scratch. "
                   "Not affiliated with or endorsed by Maxon or Red Giant."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Red Giant para o AUREA, escrito do zero. "
                   "Sem vinculo com a Maxon ou a Red Giant.")),
    "revision": dict(
        modules=["rx_motion", "rx_tools"],
        id_prefix="community.rxfx.", out="revision", cat_prefix="RX ", bundle="rx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the RE:Vision Effects tool \"{orig}\" for AUREA, written from scratch. "
                   "Not affiliated with or endorsed by RE:Vision Effects."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da RE:Vision Effects para o AUREA, escrito do "
                   "zero. Sem vinculo com a RE:Vision Effects.")),
    "silhouette": dict(
        modules=["hx_key", "hx_paint"],
        id_prefix="community.hxfx.", out="silhouette", cat_prefix="HX ", bundle="hx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Boris FX Silhouette node \"{orig}\" for AUREA, written from "
                   "scratch. Not affiliated with or endorsed by Boris FX."),
        notice_pt=("Equivalente independente do no \"{orig}\" do Boris FX Silhouette para o AUREA, escrito do zero. "
                   "Sem vinculo com a Boris FX.")),
    "plugineverything": dict(
        modules=["px_glow", "px_lens", "px_fill", "px_text", "px_motion", "px_shadow"],
        id_prefix="community.pxfx.", out="plugineverything", cat_prefix="PX ", bundle="px-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Plugin Everything tool \"{orig}\" for AUREA, written from scratch "
                   "(own maths and presets; no Plugin Everything code, presets or assets). Not affiliated with or "
                   "endorsed by Plugin Everything or aescripts."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Plugin Everything para o AUREA, escrito do "
                   "zero (matematica e presets proprios; nenhum codigo, preset ou recurso da Plugin Everything). Sem "
                   "vinculo com a Plugin Everything ou a aescripts.")),
    "bao": dict(
        modules=["bx_warp", "bx_rig", "bx_mask", "bx_tools"],
        id_prefix="community.bxfx.", out="bao", cat_prefix="BX ", bundle="bx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the BAO Plugins tool \"{orig}\" for AUREA, written from scratch "
                   "(own maths and scripts; no BAO code or assets). Not affiliated with or endorsed by BAO Plugins "
                   "or aescripts."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da BAO Plugins para o AUREA, escrito do zero "
                   "(matematica e scripts proprios; nenhum codigo ou recurso da BAO). Sem vinculo com a BAO Plugins "
                   "ou a aescripts.")),
    "videocopilot": dict(
        modules=["vx_fx", "vx_saber", "vx_flare", "vx_3d"],
        id_prefix="community.vxfx.", out="videocopilot", cat_prefix="VX ", bundle="vx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Video Copilot tool \"{orig}\" for AUREA, written from scratch "
                   "(own maths, presets and materials; no Video Copilot code, presets or assets). Not affiliated with "
                   "or endorsed by Video Copilot."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Video Copilot para o AUREA, escrito do zero "
                   "(matematica, presets e materiais proprios; nenhum codigo, preset ou recurso da Video Copilot). "
                   "Sem vinculo com a Video Copilot.")),
    "mettle": dict(
        modules=["mx_mantra", "mx_flux", "mx_shape", "mx_freeform"],
        id_prefix="community.mxfx.", out="mettle", cat_prefix="MX ", bundle="mx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Mettle tool \"{orig}\" for AUREA, written from scratch "
                   "(own maths, presets and materials; no Mettle code, presets or assets). Not affiliated with "
                   "or endorsed by Mettle or Maxon."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Mettle para o AUREA, escrito do zero "
                   "(matematica, presets e materiais proprios; nenhum codigo, preset ou recurso da Mettle). "
                   "Sem vinculo com a Mettle ou a Maxon.")),
    "crossphere": dict(
        modules=["kx_power", "kx_droste", "kx_bokeh", "kx_noise3d", "kx_kernel"],
        id_prefix="community.kxfx.", out="crossphere", cat_prefix="KX ", bundle="kx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the CROSSPHERE tool \"{orig}\" for AUREA, written from scratch "
                   "(own maths, presets and look; no CROSSPHERE code, presets or assets). Not affiliated with "
                   "or endorsed by CROSSPHERE or aescripts."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da CROSSPHERE para o AUREA, escrito do zero "
                   "(matematica, presets e visual proprios; nenhum codigo, preset ou recurso da CROSSPHERE). "
                   "Sem vinculo com a CROSSPHERE ou a aescripts.")),
    "productioncrate": dict(
        modules=["lx_glow", "lx_style", "lx_gen", "lx_3d"],
        id_prefix="community.lxfx.", out="productioncrate", cat_prefix="LX ", bundle="lx-all.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the ProductionCrate LaForge tool \"{orig}\" for AUREA, written from"
                   " scratch (own maths, presets and look; no ProductionCrate code, presets or assets). Not affiliated"
                   " with or endorsed by ProductionCrate."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do ProductionCrate LaForge para o AUREA, escrito"
                   " do zero (matematica, presets e visual proprios; nenhum codigo, preset ou recurso do"
                   " ProductionCrate). Sem vinculo com o ProductionCrate.")),
    "elementsupply": dict(
        modules=["es_fx"],
        id_prefix="community.esfx.", out="elementsupply", cat_prefix="ElementSupply ", bundle="ElementSupply Co.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the ElementSupply Co / Cinema Spice tool \"{orig}\" for AUREA, written"
                   " from scratch (own maths, presets and look; no original code, presets or assets). Not affiliated"
                   " with or endorsed by ElementSupply Co or Cinema Spice."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da ElementSupply Co / Cinema Spice para o AUREA,"
                   " escrito do zero (matematica, presets e visual proprios). Sem vinculo com a ElementSupply Co ou"
                   " a Cinema Spice.")),
    "zaebects": dict(
        modules=["zb_jpeg", "zb_mod", "zb_phys", "zb_signal"],
        id_prefix="community.zbfx.", out="zaebects", cat_prefix="Zaebects ", bundle="Zaebects Bundle.zip",
        format=3.2, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Zaebects tool \"{orig}\" for AUREA, written from scratch (own"
                   " maths, presets and look; no Zaebects code, presets or assets). Not affiliated with or endorsed"
                   " by Zaebects."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Zaebects para o AUREA, escrito do zero"
                   " (matematica, presets e visual proprios). Sem vinculo com a Zaebects.")),
    "pixelsorter": dict(
        modules=["ps_sort", "ps_motion", "ps_paint", "ps_glass"],
        id_prefix="community.pssx.", out="pixelsorter", cat_prefix="Pixel Sorter Studio ",
        bundle="Pixel Sorter Studio Bundle.zip", format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Pixel Sorter Studio tool \"{orig}\" for AUREA, written from scratch"
                   " (own maths, presets and look; no Pixel Sorter Studio code, presets or assets). Not affiliated with"
                   " or endorsed by Pixel Sorter Studio."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Pixel Sorter Studio para o AUREA, escrito do"
                   " zero (matematica, presets e visual proprios). Sem vinculo com a Pixel Sorter Studio.")),
    "workflow": dict(
        modules=["ws_flow1", "ws_flow2"],
        id_prefix="community.wsfx.", out="workflow", cat_prefix="Workflow ",
        bundle="Workflow & Utilities Bundle.zip", format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the After Effects tool \"{orig}\" for AUREA, written from scratch as an"
                   " AUREA panel (own scripts and interface; no code, presets, icons or assets of the original). Not"
                   " affiliated with or endorsed by its author."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do After Effects para o AUREA, escrito do zero"
                   " como painel do AUREA (scripts e interface proprios). Sem vinculo com o autor original.")),
    "media": dict(
        modules=["md_shaders", "md_panels"],
        id_prefix="community.mdfx.", out="media", cat_prefix="Media ",
        bundle="Media & Production Tools Bundle.zip", format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the After Effects tool \"{orig}\" for AUREA, written from scratch"
                   " (own shaders, scripts and interface; no code, presets, icons or assets of the original). Not"
                   " affiliated with or endorsed by its author."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do After Effects para o AUREA, escrito do zero"
                   " (shaders, scripts e interface proprios). Sem vinculo com o autor original.")),
    "animation": dict(
        modules=["an_shaders", "an_panels", "an_panels2"],
        id_prefix="community.anfx.", out="animation", cat_prefix="Animation ",
        bundle="Animation & Rigging Tools Bundle.zip", format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the After Effects tool \"{orig}\" for AUREA, written from scratch"
                   " (own shaders, scripts and interface; no code, presets, icons or assets of the original). Not"
                   " affiliated with or endorsed by its author."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do After Effects para o AUREA, escrito do zero"
                   " (shaders, scripts e interface proprios). Sem vinculo com o autor original.")),
    "motion": dict(
        modules=["c4_shaders", "c4_panels"],
        id_prefix="community.mofx.", out="motion", cat_prefix="Motion ",
        bundle="Shake Sauce, XOscillator Pro & Camera3D Toolkit Pro Bundle.zip", format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the After Effects tool \"{orig}\" for AUREA, written from scratch"
                   " (own shaders, scripts, presets and interface; no code, presets, icons or assets of the original)."
                   " Not affiliated with or endorsed by its author."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do After Effects para o AUREA, escrito do zero"
                   " (shaders, scripts, presets e interface proprios). Sem vinculo com o autor original.")),
    "shapes": dict(
        modules=["c6_gen", "c6_fx", "c6_fx2", "c6_panels"],
        id_prefix="community.c6fx.", out="shapes", cat_prefix="Shape ",
        bundle="Cut'n'Pack, CuttanaNir 2, Flex, Keystone, Liquids, Motion Path Pro, Origami, Splash, Super Lines, Flowers Bloom, GridTrend, keyboardFX, mazeFX, Moiré & Polka Dots Maker Bundle.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the After Effects tool \"{orig}\" for AUREA, written from scratch"
                   " (own shaders, scripts, presets and interface; no code, presets, icons or assets of the original)."
                   " Not affiliated with or endorsed by its author."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do After Effects para o AUREA, escrito do zero"
                   " (shaders, scripts, presets e interface proprios). Sem vinculo com o autor original.")),
    "text": dict(
        modules=["tx_text", "tx_panels"],
        id_prefix="community.txfx.", out="text", cat_prefix="Text ",
        bundle="ExpressCode, Karton, Textlab Pro, Text Animator Suite, TextEvo 2, TextExploder, TextFlex & Type Bundle.zip",
        format=3.1, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the After Effects tool \"{orig}\" for AUREA, written from scratch"
                   " (own shaders, scripts, presets and interface; no code, presets, icons or assets of the original)."
                   " Not affiliated with or endorsed by its author."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" do After Effects para o AUREA, escrito do zero"
                   " (shaders, scripts, presets e interface proprios). Sem vinculo com o autor original.")),
    "satori": dict(
        modules=["sa_melt", "sa_block", "sa_mosaic", "sa_trace", "sa_time"],
        id_prefix="community.safx.", out="satori", cat_prefix="Satori ",
        bundle="Satori Plugins Bundle.zip", format=3.2, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Satori plugin \"{orig}\" for AUREA, written from scratch (own maths,"
                   " presets and look; no Satori code, presets or assets). Not affiliated with or endorsed by Satori."),
        notice_pt=("Equivalente independente do plugin \"{orig}\" da Satori para o AUREA, escrito do zero"
                   " (matematica, presets e visual proprios). Sem vinculo com a Satori.")),
    "rowbyte": dict(
        modules=["rb_plexus", "rb_stipple", "rb_bdc", "rb_tv"],
        id_prefix="community.rbfx.", out="rowbyte", cat_prefix="Rowbyte ",
        bundle="Rowbyte Plugins Bundle.zip", format=3.2, version="1.0.0",
        author="aurea-plugins (independent implementation)",
        notice_en=("Independent counterpart of the Rowbyte tool \"{orig}\" for AUREA, written from scratch (own maths,"
                   " presets and look; no Rowbyte code, presets or assets). Not affiliated with or endorsed by Rowbyte."),
        notice_pt=("Equivalente independente da ferramenta \"{orig}\" da Rowbyte para o AUREA, escrito do zero"
                   " (matematica, presets e visual proprios). Sem vinculo com a Rowbyte.")),
}
# AE display names: effects are named exactly as After Effects lists them (orig), grouped under the vendor's
# category, and each suite's bundle zip carries the original product name.
AE_NAMES = {
    "cycore": ("CycoreFX HD", "CycoreFX HD.zip", "{name}"),
    "continuum": ("BCC", "BorisFX Continuum.zip", "{orig}"),
    "sapphire": ("Sapphire", "BorisFX Sapphire.zip", "{orig}"),
    "redgiant": ("RG", "Red Giant.zip", "{orig}"),
    "revision": ("RE:Vision Plug-ins", "REVisionFX Bundle.zip", "{orig}"),
    "silhouette": ("Boris FX Silhouette", "BorisFX Silhouette.zip", "Silhouette {orig}"),
    "plugineverything": ("plugin everything", "plugin everything.zip", "{orig}"),
    "bao": ("BAO", "BAO Plugins Bundle.zip", "{orig}"),
    "videocopilot": ("Video Copilot", "Video Copilot.zip", "{orig}"),
    "mettle": ("Mettle", "Mettle Plugins Bundle.zip", "{orig}"),
    "crossphere": ("Crossphere", "Crossphere Plugins Bundle.zip", "{orig}"),
    "productioncrate": ("ProductionCrate", "ProductionCrate LaForge Suite.zip", "{orig}"),
    "elementsupply": ("ElementSupply", "ElementSupply Co.zip", "{orig}"),
    "zaebects": ("Zaebects", "Zaebects Bundle.zip", "{orig}"),
    "pixelsorter": ("Pixel Sorter Studio", "Pixel Sorter Studio Bundle.zip", "{orig}"),
    "rowbyte": ("Rowbyte", "Rowbyte Plugins Bundle.zip", "{orig}"),
    "satori": ("Satori", "Satori Plugins Bundle.zip", "{orig}"),
    "workflow": ("Workflow", "Workflow & Utilities Bundle.zip", "{orig}"),
    "media": ("Media", "Media & Production Tools Bundle.zip", "{orig}"),
    "animation": ("Animation", "Animation & Rigging Tools Bundle.zip", "{orig}"),
    "motion": ("Motion", "Shake Sauce, XOscillator Pro & Camera3D Toolkit Pro Bundle.zip", "{name}"),
    "shapes": ("Shape", "Cut'n'Pack, CuttanaNir 2, Flex, Keystone, Liquids, Motion Path Pro, Origami, Splash, Super Lines, Flowers Bloom, GridTrend, keyboardFX, mazeFX, Moiré & Polka Dots Maker Bundle.zip", "{name}"),
    "text": ("Text", "ExpressCode, Karton, Textlab Pro, Text Animator Suite, TextEvo 2, TextExploder, TextFlex & Type Bundle.zip", "{name}"),
}
# Names as the current installers list them in the After Effects effect menu (Red Giant 2024+ merged installer,
# Video Copilot, RE:Vision): the vendor prefix lives in the category, not in the effect name.
_MB = {"Colorista": "Colorista", "Looks": "Looks", "Mojo": "Mojo II", "Cosmo": "Cosmo II", "Film": "Film",
       "Renoiser": "Renoiser", "Denoiser": "Denoiser III"}
_UNI = {"Holomatrix": "Holomatrix II", "Fisheye / Lens Distort": "Fisheye", "Fluo / Edge Glow": "Fluo",
        "Retro / Pixel Art": "Retro"}


def ae_fix(suite, name):
    if suite == "redgiant":
        if name.startswith("Magic Bullet "):
            return _MB.get(name[13:], name[13:])
        if name.startswith("Trapcode "):
            return name[9:]
        if name.startswith("Red Giant Universe "):
            t = name[19:]
            return "Uni." + _UNI.get(t, t)
        if name.startswith("Red Giant "):
            return name[10:]
        if name == "Knoll Light Factory (Red Giant)":
            return "Knoll Light Factory"
        if name == "Knoll Unmult (Red Giant Universe)":
            return "Uni.Knoll Unmult"
    if suite == "videocopilot":
        if name.startswith("Video Copilot "):
            return name[14:]
        if name == "Element 3D":
            return "Element"
        if name.startswith("Pro Shaders"):
            return "Element Pro Shaders"
    if suite == "revision":
        if name == "ReelSmart Motion Blur":
            return "RSMB"
        if name.startswith("RE:Vision "):
            t = name[10:]
            return {"FieldsKit": "FieldsKit Deinterlacer"}.get(t, t)
    return name


for _k, (_cat, _zip, _fmt) in AE_NAMES.items():
    if _k in SUITES:
        SUITES[_k].update(cat_prefix=_cat + " ", bundle=_zip, ae_name=_fmt)
SUITE = SUITES["cycore"]


def collect():
    effects = []
    for name in SUITE["modules"]:
        if not (HERE / f"{name}.py").exists():
            print(f"(module {name} not present, skipped)")
            continue
        mod = importlib.import_module(name)
        effects.extend(mod.EFFECTS)
        for e in mod.EFFECTS:
            e.setdefault("module", name)
            fmt = SUITE.get("ae_name")
            if fmt and not e.get("_aenamed"):
                orig = e.get("orig") or ""
                e["name"] = fmt.format(name=e["name"], orig=orig) if (orig or "{orig}" not in fmt) else e["name"]
                e["name"] = ae_fix(SUITE.get("out"), e["name"])
                e["_aenamed"] = True
    slugs = [e["slug"] for e in effects]
    dup = {s for s in slugs if slugs.count(s) > 1}
    if dup:
        raise SystemExit(f"duplicate slugs: {sorted(dup)}")
    names = [e["name"] for e in effects]
    dupn = {n for n in names if names.count(n) > 1}
    if dupn:
        raise SystemExit(f"duplicate effect names: {sorted(dupn)}")
    return effects


def manifest_for(e):
    passes = e.get("passes") or ([] if e.get("kind") == "panel" else [{"body": e["frag"]}])
    m = {
        "aureaPlugin": e.get("format", SUITE.get("format", 3)),
        "id": SUITE["id_prefix"] + e["slug"],
        "version": e.get("version", SUITE.get("version", VERSION)),
        "author": SUITE["author"],
        "name": {"en": e["name"], "pt-BR": e["name"]},
        "description": {
            "en": e["desc"] + " " + SUITE["notice_en"].format(name=e["name"], orig=e.get("orig", e["name"])),
            "pt-BR": e.get("desc_pt", e["desc"]) + " " + SUITE["notice_pt"].format(name=e["name"], orig=e.get("orig", e["name"])),
        },
        "category": SUITE["cat_prefix"] + e["cat"],
        "kind": e.get("kind", "shader"),
        "params": e.get("params", []),
    }
    if e.get("script"):
        m["script"] = "main.js"
        for k in ("ui", "strings", "permissions"):
            if e.get(k):
                m[k] = e[k]
    if m["kind"] == "panel":
        m.pop("params")
        m.pop("category")
        return m, []
    if e.get("uses"):
        m["uses"] = e["uses"]
    # Format 3.1: texture parameter storage when the uniform block would overflow (252 / 189 slots).
    slots = lib.param_slots(e["params"], e.get("uses") or ())
    limit = 189 - (5 if e.get("depth") else 0) if m["kind"] == "shader3d" else 252
    if m["aureaPlugin"] >= 3.1 and (slots > limit or e.get("texture_params")):
        m["parameterStorage"] = "texture"
    elif slots > limit:
        raise SystemExit(f"{e['slug']}: {slots} parameter slots over {limit} (needs format 3.1)")
    if e.get("depth"):
        m["sceneDepth"] = e["depth"]
    if e.get("presets"):
        m["presets"] = e["presets"]
    out_passes = []
    for i, p in enumerate(passes):
        fname = p.get("file") or ("main.frag" if len(passes) == 1 else f"pass{i + 1}.frag")
        entry = {"shader": fname}
        if p.get("target"):
            entry["target"] = p["target"]
        if p.get("scale", 1) != 1:
            entry["scale"] = p["scale"]
        if p.get("inputs"):
            entry["inputs"] = p["inputs"]
        out_passes.append((entry, p))
    m["passes"] = [x[0] for x in out_passes]
    if e.get("buffers"):
        m["buffers"] = e["buffers"]
        comp = {k: v for k, v in e["compute"].items() if k != "passes"}
        comp["passes"] = []
        for i, cp in enumerate(e["compute"]["passes"]):
            entry = {"shader": cp.get("file") or f"sim{i + 1}.comp"}
            for k in ("workgroupSize", "elements", "reads", "writes"):
                if k in cp:
                    entry[k] = cp[k]
            comp["passes"].append(entry)
        comp.setdefault("resetOnParameterChange", False)
        m["compute"] = comp
    extra = (1 if m.get("parameterStorage") == "texture" else 0) + len(e.get("textures") or {})
    for entry, _ in out_passes:
        if len(entry.get("inputs", {})) + extra > 11:
            raise SystemExit(f"{e['slug']} {entry['shader']}: inputs + textures + parameter texture over 11")
    if e.get("margin"):
        m["margin"] = e["margin"]
    if e.get("textures"):
        m["textures"] = {}
        for name, t in e["textures"].items():
            spec = {"file": "textures/" + t["asset"]}
            for k in ("colorSpace", "filter", "wrap"):
                if t.get(k):
                    spec[k] = t[k]
            m["textures"][name] = spec
    return m, out_passes


def copy_textures(e, folder):
    for t in (e.get("textures") or {}).values():
        src = ASSETS / t["asset"]
        if not src.exists():
            raise SystemExit(f"missing asset {src}; run tools/ccfx/assets.py first")
        (folder / "textures").mkdir(exist_ok=True)
        shutil.copyfile(src, folder / "textures" / t["asset"])


def write_bundles(dist_root, base):
    for old in dist_root.glob(base.replace(".zip", "*.zip")):
        old.unlink()
    files = sorted(dist_root.glob("*.aureaplugin"))
    groups, cur, size = [], [], 0
    for f in files:
        n = f.stat().st_size
        if cur and size + n > BUNDLE_LIMIT:
            groups.append(cur)
            cur, size = [], 0
        cur.append(f)
        size += n
    if cur:
        groups.append(cur)
    names = []
    for i, g in enumerate(groups):
        name = base if len(groups) == 1 else base.replace(".zip", f".part{i + 1}.zip")
        with zipfile.ZipFile(dist_root / name, "w", zipfile.ZIP_STORED) as z:
            for f in g:
                z.write(f, f.name)
        names.append(name)
    return names


FORBIDDEN_JS = ("class ", "async ", "await ", "function*", "yield ", "eval(", "new Function", "import ", "require(",
                "globalThis", "window.", "document.")


def script_check(path):
    """Syntax check with node (AureaScript is an ES2020 subset) plus the features AureaScript refuses."""
    text = path.read_text(encoding="utf-8")
    for bad in FORBIDDEN_JS:
        if bad in text:
            return f"uses '{bad.strip()}', which AureaScript refuses"
    import re as _re
    # regular-expression literals: a slash after ( , = : [ ! & | ? { } ; or return
    code = _re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`', '""', text)
    code = _re.sub(r"//[^\n]*", "", code)
    if _re.search(r"[{,]\s*(?:get|set)\s+\w+\s*\(", code):
        return "uses a getter or setter in a literal, which AureaScript refuses"
    if _re.search(r"(?:^|[(,=:\[!&|?{};]|return)\s*/(?![/*])[^/\n]+/[gimsuy]*", code, _re.M):
        return "looks like a regular-expression literal, which AureaScript refuses"
    r = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
    return r.stderr.strip() if r.returncode else ""


def glsl_check_compute(m, folder, errors):
    elements = max(b["count"] for b in m["buffers"])
    for entry in m["compute"]["passes"]:
        src = (folder / entry["shader"]).read_text(encoding="utf-8")
        header = lib.emulated_compute_header(m, entry)
        with tempfile.NamedTemporaryFile("w", suffix=".comp", delete=False) as fh:
            fh.write(header + src + lib.emulated_compute_main(entry.get("elements", elements)))
            tmp = fh.name
        r = subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.0", "-o", "/dev/null", tmp],
                           capture_output=True, text=True)
        Path(tmp).unlink()
        if r.returncode != 0:
            errors.append(f"{m['id']} {entry['shader']} (header lines: {header.count(chr(10))}):\n"
                          + r.stdout.strip().replace(tmp, entry["shader"]))


def glsl_check(m, folder, out_passes, errors):
    for i, (entry, p) in enumerate(out_passes):
        src = (folder / entry["shader"]).read_text(encoding="utf-8")
        header = lib.emulated_header(m, i, list(entry.get("inputs", {}).keys()))
        with tempfile.NamedTemporaryFile("w", suffix=".frag", delete=False) as fh:
            fh.write(header + src + lib.EMULATED_MAIN)
            tmp = fh.name
        r = subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.0", "-o", "/dev/null", tmp],
                           capture_output=True, text=True)
        Path(tmp).unlink()
        if r.returncode != 0:
            hl = header.count("\n")
            msg = r.stdout.strip().replace(tmp, entry["shader"])
            errors.append(f"{m['id']} {entry['shader']} (header lines: {hl}):\n{msg}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-glsl", action="store_true")
    ap.add_argument("--only", help="comma-separated slugs")
    ap.add_argument("--modules", help="comma-separated module names (default: all of the suite)")
    ap.add_argument("--suite", default="cycore", choices=sorted(SUITES))
    args = ap.parse_args()
    global SUITE
    SUITE = dict(SUITES[args.suite])
    if args.modules:
        SUITE["modules"] = args.modules.split(",")

    src_root = ROOT / SUITE["out"] / "src"
    dist_root = ROOT / SUITE["out"] / "dist"
    effects = collect()
    partial = bool(args.only or args.modules)
    if args.only:
        wanted = set(args.only.split(","))
        effects = [e for e in effects if e["slug"] in wanted]
    if not partial:
        for d in (src_root, dist_root):
            if d.exists():
                shutil.rmtree(d)
    src_root.mkdir(parents=True, exist_ok=True)
    dist_root.mkdir(parents=True, exist_ok=True)

    errors = []
    catalog = []
    for e in effects:
        folder = src_root / e["slug"]
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        m, out_passes = manifest_for(e)
        for entry, p in out_passes:
            code = lib.assemble(p["body"], p.get("libs", e.get("libs", ())))
            banner = f"// {e['name']} - {entry['shader']}\n// Generated by tools/ccfx/build.py; edit the fx_*.py source, not this file.\n"
            (folder / entry["shader"]).write_text(banner + code, encoding="utf-8")
        for cp, entry in zip((e.get("compute") or {}).get("passes", []), m.get("compute", {}).get("passes", [])):
            code = "// ---- effect ----\n" + cp["body"].strip() + "\n"   # compute: no fragment helper library
            (folder / entry["shader"]).write_text(f"// {e['name']} - {entry['shader']}\n" + code, encoding="utf-8")
        if e.get("script"):
            (folder / "main.js").write_text(f"// {e['name']} - main.js (generated by tools/ccfx/build.py)\n" + e["script"],
                                            encoding="utf-8")
            err = script_check(folder / "main.js")
            if err:
                errors.append(f"{m['id']} main.js: {err}")
        (folder / "plugin.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        copy_textures(e, folder)
        for rel, data in (e.get("files") or {}).items():      # generated package files (panel images and the like)
            dst = folder / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        try:
            pack_plugin.check(folder)
        except pack_plugin.Invalid as exc:
            errors.append(f"{m['id']}: manifest: {exc}")
            continue
        if not args.no_glsl:
            glsl_check(m, folder, out_passes, errors)
            if m.get("buffers"):
                glsl_check_compute(m, folder, errors)
        pkg = dist_root / f"{e['slug']}.aureaplugin"
        pack_plugin.pack(folder, pkg)
        catalog.append({"slug": e["slug"], "name": e["name"], "orig": e.get("orig", ""), "category": e["cat"], "id": m["id"],
                        "kind": m["kind"], "passes": len(m.get("passes", [])), "params": len(m.get("params", [])),
                        "script": bool(e.get("script")),
                        "textures": len(m.get("textures", {})), "bytes": pkg.stat().st_size,
                        "notes": e.get("notes", "")})

    if not partial:
        print("bundles:", ", ".join(write_bundles(dist_root, SUITE["bundle"])))
        (ROOT / SUITE["out"] / "catalog.json").write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
                                                     encoding="utf-8")
    print(f"{len(catalog)} plugins packed, {len(errors)} errors")
    for err in errors:
        print("-" * 70)
        print(err)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
