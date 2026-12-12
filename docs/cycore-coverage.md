# Cycore Effects coverage in Aurea

Source list: the CycoreFX HD plug-in list (cycorefx.com, 73 effects), which is
the set Adobe bundles with After Effects as "Cycore Effects".

Status legend

- **Native (CC)**: Aurea already maps the After Effects matchName, so `Effects.addProperty("CC …")` in scripts and imported projects work as-is.
- **Native (alt)**: Aurea has a built-in effect that does the same job under its own name and parameters. Add it from the effect list by the key shown.
- **Plugin**: implemented in this repository (`plugins/cycore/…`), installed as `plugin.<id>`.

All plugin code is an original reimplementation written for Aurea. No Cycore or Adobe code, binaries or assets are used; only effect and parameter names are kept so the controls feel familiar.

| Menu | Effect | Status | Aurea key / plugin |
| --- | --- | --- | --- |
| Blur & Sharpen | CC Cross Blur | Native (CC) | `aurea.blur.cross` |
| Blur & Sharpen | CC Radial Blur | Native (alt) | `aurea.blur.radial` |
| Blur & Sharpen | CC Radial Fast Blur | Native (CC) | `aurea.blur.zoom` |
| Blur & Sharpen | CC Vector Blur | Native (alt) | `aurea.blur.vector_blur` |
| Channel | CC Composite | Plugin | `com.mcp.cycore.composite` |
| Color Correction | CC Color Neutralizer | Native (CC) | `aurea.color.color_neutralizer` |
| Color Correction | CC Color Offset | Native (alt) | `aurea.color.color_offset` |
| Color Correction | CC Kernel | Native (alt) | `aurea.stylize.kernel` |
| Color Correction | CC Toner | Native (CC) | matchName `CC Toner` |
| Distort | CC Bend It | Native (alt) | `aurea.distort.bend` |
| Distort | CC Bender | Native (alt) | `aurea.distort.bender` |
| Distort | CC Blobbylize | Native (alt) | `aurea.stylize.blobby` |
| Distort | CC Flo Motion | Native (alt) | `aurea.distort.flow_pinch` |
| Distort | CC Griddler | Native (alt) | `aurea.distort.griddler` |
| Distort | CC Lens | Plugin | `com.mcp.cycore.lens` |
| Distort | CC Page Turn | Native (alt) | `aurea.distort.page_turn` |
| Distort | CC Power Pin | Native (CC) | `aurea.distort.corner_pin` |
| Distort | CC Ripple Pulse | Plugin | `com.mcp.cycore.ripplepulse` |
| Distort | CC Slant | Native (alt) | `aurea.distort.slant` |
| Distort | CC Smear | Native (alt) | `aurea.distort.smear` |
| Distort | CC Split | Native (alt) | `aurea.distort.split` |
| Distort | CC Split 2 | Plugin | `com.mcp.cycore.split2` |
| Distort | CC Tiler | Native (alt) | `aurea.stylize.tiler` |
| Generate | CC Glue Gun | Plugin | `com.mcp.cycore.gluegun` |
| Generate | CC Light Burst 2.5 | Native (alt) | `aurea.light.light_burst` |
| Generate | CC Light Rays | Native (CC) | matchName `CC Light Rays` |
| Generate | CC Light Sweep | Native (alt) | `aurea.light.sweep` |
| Generate | CC Threads | Native (CC) | `aurea.stylize.threads` |
| Keying | CC Simple Wire Removal | Native (CC) | `aurea.key.simple_wire_removal` |
| Perspective | CC Cylinder | Native (alt) | `aurea.distort.cylinder_wrap` |
| Perspective | CC Environment | Native (CC) | `aurea.stylize.environment` |
| Perspective | CC Sphere | Native (alt) | `aurea.distort.sphere_wrap` |
| Perspective | CC Spotlight | Native (alt) | `aurea.light.spotlight` |
| Simulation | CC Ball Action | Plugin | `com.mcp.cycore.ballaction` (also similar: `aurea.stylize.ball_grid`) |
| Simulation | CC Bubbles | Plugin | `com.mcp.cycore.bubbles` |
| Simulation | CC Drizzle | Native (alt) | `aurea.distort.drizzle` |
| Simulation | CC Hair | Plugin | `com.mcp.cycore.hair` |
| Simulation | CC Mr. Mercury | Plugin | `com.mcp.cycore.mrmercury` |
| Simulation | CC Particle Systems II | Plugin | `com.mcp.cycore.particlesystems2` |
| Simulation | CC Particle World | Plugin | `com.mcp.cycore.particleworld` |
| Simulation | CC Pixel Polly | Plugin | `com.mcp.cycore.pixelpolly` |
| Simulation | CC Rain | Native (CC) | `aurea.generate.rain` |
| Simulation | CC Rainfall | Plugin | `com.mcp.cycore.rainfall` |
| Simulation | CC Scatterize | Native (alt) | `aurea.stylize.scatter` |
| Simulation | CC Snow | Native (CC) | `aurea.generate.snow` |
| Simulation | CC Snowfall | Plugin | `com.mcp.cycore.snowfall` |
| Simulation | CC Star Burst | Plugin | `com.mcp.cycore.starburst` (also similar: `aurea.stylize.star_field`) |
| Stylize | CC Block Load | Native (alt) | `aurea.transition.block_load` |
| Stylize | CC Burn Film | Native (alt) | `aurea.transition.burn_film` |
| Stylize | CC Glass | Native (alt) | `aurea.stylize.glass` |
| Stylize | CC HexTile | Native (alt) | `aurea.stylize.hex_tile` |
| Stylize | CC Kaleida | Native (alt) | `aurea.distort.kaleidoscope` |
| Stylize | CC Mr. Smoothie | Plugin | `com.mcp.cycore.mrsmoothie` |
| Stylize | CC Plastic | Native (alt) | `aurea.stylize.plastic` |
| Stylize | CC Repetile | Native (alt) | `aurea.stylize.repeat_tile` |
| Stylize | CC Threshold | Native (alt) | `aurea.color.threshold` |
| Stylize | CC Threshold RGB | Native (alt) | `aurea.color.threshold_rgb` |
| Stylize | CC Vignette | Native (CC) | `aurea.stylize.vignette` (matchName `CS Vignette`) |
| Time | CC Force Motion Blur | Plugin | `com.mcp.cycore.forcemotionblur` |
| Time | CC Time Blend | Plugin | `com.mcp.cycore.timeblend` |
| Time | CC Time Blend FX | Plugin | `com.mcp.cycore.timeblendfx` |
| Time | CC Wide Time | Native (alt) | `aurea.time.wide_time` |
| Transition | CC Glass Wipe | Native (CC) | `aurea.transition.glass_wipe` |
| Transition | CC Grid Wipe | Native (CC) | `aurea.transition.grid_wipe` |
| Transition | CC Image Wipe | Plugin | `com.mcp.cycore.imagewipe` |
| Transition | CC Jaws | Native (CC) | `aurea.transition.jaws` |
| Transition | CC Light Wipe | Native (CC) | `aurea.transition.light_wipe` |
| Transition | CC Line Sweep | Native (CC) | `aurea.transition.line_sweep` |
| Transition | CC Radial Scale Wipe | Native (alt) | `aurea.transition.radial_scale_wipe` |
| Transition | CC Scale Wipe | Native (CC) | `aurea.transition.scale_wipe` |
| Transition | CC Twister | Native (alt) | `aurea.distort.twister` |
| Transition | CC WarpoMatic | Native (CC) | `aurea.transition.warpomatic` |
| Utility | CC Overbrights | Native (CC) | `aurea.color.overbrights` |

Totals: 20 native (CC), 33 native (alt), 20 plugins = 73.

## Known differences in the plugins

- **Plugins cannot register an After Effects matchName**, so scripts must add them by plugin key (`plugin.com.mcp.cycore.…`), not by `"CC …"`.
- **CC Composite**: an Aurea effect only sees its own input, so the original image has to be picked in *Original Layer* (for example an un-effected duplicate). Without it the effect composites the input over itself.
- **CC Time Blend / Time Blend FX / Force Motion Blur** use the previous rendered frame (`uses: history`). They are exact during playback and export from the start; after a jump the accumulation restarts. Force Motion Blur is a temporal average, not true sub-frame rendering. Time Blend FX is a single instance: *Paste* keeps the current frame in front of the accumulation, *Blend* mixes them.
- **CC Glue Gun** needs the path of Brush Position over time. A per-frame script records it while frames play; the *Trail (auto)* parameters are internal and filled automatically.
- **Particle effects** (Particle Systems II, Particle World, Mr. Mercury) are closed-form, so scrubbing and export match; the visible particle count is capped (200 / 180 / 96 per pixel loop) to keep mobile GPUs fast.
- Parameter ranges and units follow the After Effects controls where they are documented; the exact look is an approximation.
