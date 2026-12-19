# Claude rebuild: hx/kx/vx/rx (46 plugins, v2.0.0)

Vendor identification: hx_all = Boris FX Silhouette nodes, kx_all =
CROSSPHERE, vx_all = Video Copilot, rx_all = RE:Vision Effects.
Per-bundle research: claude_hx.md, claude_kx.md, claude_vx.md, claude_rx.md.
Generators: tools/batches/claude_{hx,kx,vx,rx}.py.

Common fixes: invented HX/KX/VX/RX name prefixes removed -> original AE
search names (Silhouette plain node names; Crossphere plain; VC Color
Vibrance keeps VC, Heat Distortion/Element 3D/Optical Flares/Pro
Shaders/Saber/Twitch plain; DE:Flicker, DE:Noise, FieldsKit, ReelSmart
Motion Blur, PV Feather, RE:Fill/RE:Flex/RE:Lens/RE:Map/RE:Match,
Twixtor, Shade/Shape, SmoothKit, Video Gogh). Categories: Boris FX
Silhouette / Crossphere / Video Copilot / RE:Vision Effects (all <=32).
IDs: community.{silhouette,crossphere,video-copilot,revisionfx}.<slug>.
All 50-65 functional params, exactly 14 non-empty presets (Default =
explicit defaults), original controls first, promo/usable defaults,
generic finishing last neutral. Bloated pass pyramids reduced
(Defocus 28->3, Glow 19->4, Z Defocus 15->4, Element 3D 21->3,
PV Feather 17->6, RE:Fill 20->6, SmoothKit 17->2, Shade/Shape 15->3);
sparse rx/hx param sets (4-18) expanded with node-relevant pro controls;
kx/vx bloat (up to 167 params) trimmed to usable original controls.

Honest limits (also in descriptions): Element 3D/Pro Shaders no model
import or asset library; PixelBlend Accelerator ships built-in kernels,
cannot load .pbk (original listed as Pixel Bender Accelerator);
RE:Vision flow is local Lucas-Kanade approximation, one history frame,
Twixtor needs next-frame layer; Power Matte no ML/trimap; Twitch Time
from previous frame.

Validation (re-run by coordinator): pack_plugin.py --check 46/46 ok;
50-65 params / 14 presets / non-empty sets / no unused params for all
46; GLSL stock stub 81/81 passes (hx+rx+non-3d kx/vx), extended
shader3d stub (/tmp/glslwasm/check3d.mjs) 29/29 (kx+vx). No main.js
panels in these bundles. No device render test yet.
