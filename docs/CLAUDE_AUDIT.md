# Claude bundles audit (2026-12-19)
478 plugins, 23 zips. shader 406, panel 43, shader3d 29.
- 126 plugins have empty preset set:{} -> AUREA app REJECTS at install.
- Shader params median 20 (311/435 under 30), presets median 4 (371 under 10).
- Effect names use invented prefixes (CX/GX/SX/HX/KX/LX/MX/BX/PX/RX/VX)
  instead of original AE search names (BCC/S_/Uni./CC/plain vendor names).
  Bundle zips abbreviated (gx-all.zip) -> hard to find/search.
- 43 panels have no category.
Fix plan: rebuild in claude-src/<bundle>/<slug> in place: original AE name,
proper category, non-empty presets (14), 50-65 functional params for shaders,
original controls first, promo defaults, core concept check vs original,
research notes in docs/research/claude_<bundle>.md. Then rebundle with
original vendor names (e.g. BorisFX_Continuum.zip) and replace Drive files.
