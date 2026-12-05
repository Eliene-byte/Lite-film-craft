# LiteCraft app icon

**Mark:** a film frame with a play mark and a speed stroke, in white and cyan on a dark tile.
It reads at 16 px (the play mark is the only detail left, which is the point) and is drawn from
one SVG.

## Palette

| Colour | Hex | Used for |
|---|---|---|
| Ink / field bottom | `#0b0d12` | the tile's gradient end |
| Field top | `#252a36` | the tile's gradient start |
| Paper | `#f4f6fa` | frame and play mark |
| Accent (LiteCraft cyan) | `#22d3ee` | sprocket holes and the speed stroke |

## Geometry

- A 512-unit viewBox, full-bleed rounded square `rx=112`.
- The frame is a 16-unit stroke (`104,136` to `408,376`, `rx=30`); the play mark is a triangle
  from `(232,218)`–`(232,300)`–`(306,259)`; four 18-unit sprocket holes sit along the top edge;
  two round-capped strokes leave the lower-right corner.
- macOS renders (`litecraft.icns`, `litecraft-macos-512.png`) put the tile in Apple's grid (824
  of 1024 px, transparent margin). Windows, Linux and the web use the full-bleed tile.

## Rendering

```sh
python3 packaging/icons-litecraft.py
```

Pure Python (no resvg, no ImageMagick, no iconutil): it draws every output listed below and is
the source of the committed files. `packaging/icons.sh` still works where resvg is installed
and is the path to use if the artwork ever becomes a traced drawing rather than geometry.

## Files

| File | What |
|---|---|
| `litecraft.svg` | canonical artwork (the geometry above) |
| `litecraft-small.svg` | copy used for the Linux scalable icon |
| `litecraft-1024.png` | 1024 px render |
| `litecraft-macos-512.png` | runtime Dock icon on macOS (embedded by `apps/litecraft/src/main.rs`) |
| `litecraft.icns` | macOS bundle icon (`CFBundleIconFile`) |
| `litecraft.ico` | Windows icon, 16–256 px (embedded in `litecraft.exe` by `apps/litecraft/build.rs`) |
| `hicolor/<size>/apps/io.github.eliene.litecraft.png`, `hicolor/scalable/…svg` | Linux icon theme, used by `packaging/linux/io.github.eliene.litecraft.desktop` |
| `litecraft-nightly*` | the Nightly channel's recolour (deeper field); see `nightly-provenance.json` |

Licence: MIT OR Apache-2.0 ([LICENSE.txt](LICENSE.txt)); the LiteCraft name and mark are
trademarks ([../docs/brand/LICENSE-brand.txt](../../docs/brand/LICENSE-brand.txt)).
