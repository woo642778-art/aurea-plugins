#!/usr/bin/env python3
"""Batch 6 (particle / compute / state simulation) classification + metadata.

Classification is by effect id, from three kinds of evidence gathered by
tools/particle_inventory.py over the whole catalogue (2,533 shader /
shader3d effects; panel/audio hold no particle system):

  * manifest declaration -- `compute` / `buffers` (exactly one effect:
    Newton), `uses: [history]`, pass count / targets / inputs;
  * shader evidence -- aurea_history sampling, particle loops, the
    AUREA_COMPUTE_VALID gate and aurea_load_<buffer>() reads;
  * original-control evidence -- emitter / birth-rate / physics /
    collision parameter labels (generic v3 "X / Y" labels excluded).

Tiers (see batches/particle-compute.md for the full judgement):

  compute            manifest compute passes + state buffers. The host
                     runs the deterministic state-buffer interface
                     (patch 0007); shaders gate on aurea_sim_valid_f
                     and keep their analytic fragment fallback at 0.
  stateful-analytic  original is a state simulation (batch 5's six,
                     minus Newton) but the converted shader is a
                     closed-form particle/point evaluation plus a
                     history-trail blend. Deterministic as-is; a state
                     buffer is the upgrade path for animated emitters,
                     collisions and aux systems, not a correctness fix.
  particle-system    emitter system implemented analytically
                     (closed-form age/life). Same upgrade note.
  physics-geometry   shatter / scatter / soft-body style geometry
                     physics, analytic.
  feedback           self-output feedback (batch 5 selfOutput set) or
                     agent deposit/decay (Physarum): needs the
                     feedback-texture / checkpoint semantics, which
                     patch 0003 already supplies for history and
                     0007 declares uniformly.
  weather            procedural particle look (rain/snow/fire/...),
                     analytic, no state required.

attach(effect, manifest=None) adds only x-compat.simulation (and
"simulation" in x-compat.uses). Ids, parameter order, enum options,
preset ids/values and pass shaders are untouched; the Newton shader
change (state-buffer uniforms) lives in convert.py, not here.
"""

COMPUTE = {
    "community.motion-boutique.newton",
}

STATEFUL_ANALYTIC = {
    "community.gxfx.particular",
    "community.gxfx.form",
    "community.gxfx.tao",
    "community.rbfx.plexus",
    "community.superluminal.superluminal-stardust",
}

PARTICLE_SYSTEM = {
    "community.borisfx-continuum.particle-illusion",
    "community.borisfx-continuum.particle-emitter-3d",
    "community.borisfx-continuum.2d-particles",
    "community.borisfx-continuum.particle-array-3d",
    "community.borisfx-continuum.bcc-particle-illusion-dissolve",
    "community.boris-fx.particle-illusion",
    "community.genarts.monsters-particleillusion",
    "community.ccfx.particle-systems-ii",
    "community.ccfx.particle-world",
    "community.ae-native.particle-playground",
    "community.olm.olm-particles",
    "community.ignite-pro.atomic-particles",
    "community.extra-missing3.particlemetrix",
    "community.premiere-resolve-plugins.krokodove-particles",
    "community.premiere-resolve-plugins.vonk-particles",
    "community.furikake.furikake",
    "community.c6fx.splash",
    "community.digieffects.fairy-dust",
    "community.zbfx.zb-vectory",
    "community.ae-native.foam",
    "community.ccfx.mr-mercury",
    "community.digieffects.bubbles",
    "community.ccfx.bubbles",
    "community.yanobox.nodes",
    "community.mettle.flux",
    "community.video-copilot.element-3d",
}

PHYSICS_GEOMETRY = {
    "community.ae-native.shatter",
    "community.ignite-pro.shatter",
    "community.borisfx-continuum.3d-image-shatter",
    "community.borisfx-continuum.3d-extruded-image-shatter",
    "community.ccfx.pixel-polly",
    "community.ccfx.scatterize",
    "community.borisfx-continuum.scatterize",
    "community.ccfx.ball-action",
    "community.anfx.soft-body-2",
    "community.ae-native.card-dance",
    "community.ae-native.wave-world",
    "community.ccfx.hair",
    "community.ccfx.glue-gun",
    "community.newblue.newblue-transition-grid-explosion",
    "community.dust-transition.dust-transition-fx",
    "community.irrealix.dust-transition",
    "community.ae-native.scatter",
}

# Inventoried but never rewritten: the user's own DustTransition copy
# conflicts with agent installs and they install it themselves
# (standing instruction). Metadata injection skips it.
EXCLUDED_FROM_METADATA = {"community.irrealix.dust-transition"}

FEEDBACK = {
    # Batch 5 selfOutput[-1] set (time-cache.md), plus Physarum whose
    # deposit/decay/diffusion agent field is a state texture in the
    # original and an analytic stand-in here (no history declared).
    "community.borisfx-sapphire.feedback",
    "community.borisfx-sapphire.feedback-bubble",
    "community.borisfx-sapphire.feedback-distort",
    "community.borisfx-sapphire.trails",
    "community.borisfx-continuum.trails",
    "community.borisfx-continuum.trails-basic",
    "community.fxhome.motion-trails",
    "community.gxfx.datamosh",
    "community.studio-autodidact.datamosh-2",
    "community.borisfx-sapphire.pixel-mosh",
    "community.pssx.motion-mosh",
    "community.ccfx.time-blend",
    "community.ccfx.time-blend-fx",
    "community.zbfx.zb-physarum",
    # Analytic trails/mosh (no history declared; same feedback look,
    # closed-form echo instead of a state texture).
    "community.borisfx-sapphire.trails-diffuse",
    "community.genarts.monsters-trailz",
    "community.premiere-resolve.premiere-zoom-trails",
    "community.premiere-resolve.resolve-motion-trails",
    "community.datamosh-tool.datamosh-tool",
    "community.borisfx-sapphire.dissolve-pixel-mosh",
}

WEATHER = {
    "community.ccfx.rainfall",
    "community.ccfx.snowfall",
    "community.ccfx.rainfall",
    "community.ccfx.cc-rain",
    "community.ccfx.cc-snow",
    "community.ccfx.drizzle",
    "community.lxfx.crates-rain",
    "community.digieffects.fire",
    "community.digieffects.rainfall",
    "community.digieffects.snowstorm",
    "community.digieffects.sparks",
    "community.digieffects.fireworks",
    "community.digieffects.smoke",
    "community.ignite-pro.rain-on-glass",
    "community.ignite-pro.blood-spray",
    "community.ignite-pro.gunfire",
    "community.borisfx-continuum.snow",
    "community.borisfx-continuum.rain",
    "community.borisfx-continuum.smoke-and-fog",
    "community.genarts.monsters-fire",
    "community.genarts.monsters-rain",
    "community.genarts.monsters-smoke",
    "community.genarts.monsters-snow",
    "community.genarts.monsters-fireworks",
    "community.genarts.monsters-starfield",
    "community.newblue.newblue-transition-confetti",
    "community.fxhome.fxhome-fire",
    "community.extra-missing3.yanobox-storm",
    "community.premiere-resolve.resolve-rain",
    "community.premiere-resolve.resolve-snow",
    "community.premiere-resolve-plugins.krokodove-fire",
    "community.premiere-resolve-plugins.krokodove-smoke",
    "community.premiere-resolve-plugins.krokodove-rain",
    "community.premiere-resolve-plugins.krokodove-snow",
    "community.borisfx-sapphire.dust",
    "community.borisfx-sapphire.sparkles",
    "community.borisfx-sapphire.sparkles-color",
    # Fluid look, analytic flow warp (no Navier-Stokes state).
    "community.genarts.monsters-fluidz",
    "community.fluidmap.fluidmap",
}

TIERS = [
    ("compute", COMPUTE),
    ("stateful-analytic", STATEFUL_ANALYTIC),
    ("particle-system", PARTICLE_SYSTEM),
    ("physics-geometry", PHYSICS_GEOMETRY),
    ("feedback", FEEDBACK),
    ("weather", WEATHER),
]

ALL = set()
for _tier, _ids in TIERS:
    ALL |= _ids


def tier_of(effect_id):
    for tier, ids in TIERS:
        if effect_id in ids:
            return tier
    return None


def simulation_for(effect_id, manifest=None):
    """x-compat.simulation declaration for an inventoried effect, else None.

    `manifest` (the AUREA plugin.json) supplies the compute/buffer
    declaration verbatim for the compute tier so the metadata cannot
    drift from the source; without it the converted effect's existing
    x-compat.compute/buffers are used by attach().
    """
    tier = tier_of(effect_id)
    if tier is None:
        return None
    if tier == "compute":
        compute = (manifest or {}).get("compute") or {}
        buffers = (manifest or {}).get("buffers") or []
        return {
            "tier": tier,
            "kind": "state-buffer",
            "deterministic": True,
            "resim": "checkpoint",
            "checkpointInterval": int(compute.get("checkpointInterval", 15)),
            "stepsPerFrame": int(compute.get("stepsPerFrame", 1)),
            "resetOnParameterChange": bool(
                compute.get("resetOnParameterChange", True)),
            "buffers": [
                {"name": b["name"], "type": b.get("type", "vec4"),
                 "count": int(b.get("count", 0))}
                for b in buffers
            ],
            "computePasses": [
                {"shader": p.get("shader", ""),
                 "workgroupSize": int(p.get("workgroupSize", 1)),
                 "elements": int(p.get("elements", 0)),
                 "reads": list(p.get("reads") or []),
                 "writes": list(p.get("writes") or [])}
                for p in compute.get("passes") or []
            ],
            "fallback": "analytic fragment path when aurea_sim_valid_f=0",
            "basis": "manifest compute+buffers declaration; fragment "
                     "passes gate on AUREA_COMPUTE_VALID and read "
                     "aurea_load_<buffer>()",
        }
    if tier == "stateful-analytic":
        return {
            "tier": tier, "kind": "analytic", "deterministic": True,
            "resim": "closed-form", "statefulOriginal": True,
            "historyTrails": True, "buffers": [], "computePasses": [],
            "upgrade": "state buffer for animated emitter / collisions "
                       "/ aux systems (birth-time sampling)",
            "basis": "batch 5 stateful set; shader is closed-form "
                     "particle/point evaluation, history only blends "
                     "decayed previous frame (trails)",
        }
    if tier == "feedback":
        return {
            "tier": tier, "kind": "feedback-texture",
            "deterministic": True, "resim": "checkpoint",
            "checkpointInterval": 30, "selfOutput": [-1],
            "buffers": [], "computePasses": [],
            "basis": "self-output feedback accumulation (batch 5 "
                     "selfOutput) or agent deposit/decay field",
        }
    kind = {
        "particle-system": "analytic-emitter",
        "physics-geometry": "analytic-physics",
        "weather": "procedural-analytic",
    }[tier]
    return {
        "tier": tier, "kind": kind, "deterministic": True,
        "resim": "closed-form", "buffers": [], "computePasses": [],
        "birthTimeSampling": False,
        "basis": "emitter/physics controls present, shader evaluates "
                 "particles in closed form from time; no state buffer "
                 "or history declared",
    }


def attach(effect, manifest=None):
    """Add x-compat.simulation to a converted effect. Returns True if
    the effect is in the particle/compute inventory."""
    if effect.get("id", "") in EXCLUDED_FROM_METADATA:
        return False
    sim = simulation_for(effect.get("id", ""), manifest)
    if sim is None:
        return False
    compat = effect.setdefault("x-compat", {})
    if sim["tier"] == "compute" and not sim["buffers"]:
        # No manifest at hand (applying to an already-converted file):
        # reuse the buffers the converter already recorded, and the
        # known Newton compute declaration shape.
        sim["buffers"] = [
            {"name": b["name"], "type": b.get("type", "vec4"),
             "count": int(b.get("count", 0))}
            for b in compat.get("buffers") or []
        ]
        if not sim["computePasses"]:
            names = [b["name"] for b in sim["buffers"]]
            sim["computePasses"] = [
                {"shader": s, "workgroupSize": 32, "elements": 32,
                 "reads": names, "writes": names}
                for s in ("forces.comp", "integrate.comp",
                          "collide.comp", "collide2.comp")
            ]
    compat["simulation"] = sim
    uses = compat.setdefault("uses", [])
    if "simulation" not in uses:
        uses.append("simulation")
    return True
