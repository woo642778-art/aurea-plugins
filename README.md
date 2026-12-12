# aurea-plugins

Plugins for the Aurea motion editor.

## Cycore Effects

`plugins/cycore/` holds original reimplementations of the Cycore (CC) effects
that Aurea does not already have. Together with Aurea's built-in effects they
cover all 73 Cycore effects; see [docs/cycore-coverage.md](docs/cycore-coverage.md).

Each plugin folder is a complete Aurea package (`plugin.json` plus GLSL and,
where needed, a per-frame script).

### Install

- Through AureaMCP: `install_plugin` with the folder's files
  (`python3 tools/payload.py plugins/cycore/cc-lens` prints the `files` array).
- By hand: zip the folder as `<name>.aureaplugin` and open it in
  *Effects → Plugins: install and manage → Install plugin*.

### Check offline

`tools/preview.py` rebuilds the Aurea shader header, compiles each pass with
OpenGL 4.5 (headless llvmpipe works) and renders a test frame:

```
pip install moderngl numpy pillow
python3 tools/preview.py plugins/cycore/cc-bubbles --time 1.5 --out bubbles.png
./tools/check_all.sh
```

The device compile at install time remains the authority.
