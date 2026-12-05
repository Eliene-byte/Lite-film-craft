# Running LiteCraft on 2010-era hardware

LiteCraft keeps every feature on old machines: nothing is removed or hidden. What changes is
*how much* memory the caches may hold, *at what resolution* the monitors compose, and *which*
renderer draws the interface. This page says what a 2010 machine can honestly expect, which
switches do the work, and how to set them all at once.

## What "2010 hardware" means here

The target is a machine of roughly this class — a first- or second-generation Core i5/i7, a
Phenom II, 4 GB of RAM, and a GPU of the DirectX 10 / OpenGL 3.2 era:

| | Minimum | Comfortable |
|---|---|---|
| CPU | 2 cores, 2.4 GHz, x86-64 | 4 cores, 3.0 GHz |
| RAM | 4 GB (2 GB is below what a 1080p timeline needs) | 8 GB |
| GPU | DX10 / GL 3.2 class, 512 MB, or none (CPU renderer) | DX11 / GL 4.3, 1 GB |
| Disk | 7200 rpm HDD for the media | SSD for media and cache |
| Display | 1280 × 720 | 1920 × 1080 |
| OS | Windows 10 64-bit, macOS 10.15, 64-bit Linux with glibc 2.28 | as above, newer |

The graphics stack (`wgpu`) needs DirectX 12 on Windows and Metal on macOS, so Windows 7 and
macOS 10.13 are **not** targets: a 2010 machine runs LiteCraft on Windows 10 or a current Linux
distribution, which is what such a machine should run anyway.

**Honest expectations at the minimum.** Interface, editing, trimming, colour, keyframes, titles,
captions, audio and export all work. What will *not* feel modern:

* **Playback of 1080p H.264** holds ~12–25 fps at quarter resolution on 2 cores; 720p is smooth.
  ProRes, DNxHD and 4:2:2 footage from old cameras decode faster than consumer H.264.
* **4K playback** is real-time only through proxies or at 1/8. Exporting 4K is possible and
  correct, just slow (a 5-minute 1080p H.264 export takes 15–30 minutes on 2 cores).
* **GPU effects** (blur, blend modes, colour-managed compositing) fall back to the CPU
  compositor when the GPU cannot render `Rgba16Float` targets — correctly, but three to five
  times slower.
* **Scrubbing** with audio, waveforms and thumbnails all enabled is the heaviest thing the UI
  does; the frame cache and the preview ceiling below are what keep it usable.

If the app opens but the picture stutters, the profile below is the first thing to try; if it
still stutters, 1/8 preview plus proxies (`Settings ▸ Media ▸ Proxies`) is the honest floor.

## The 2010 profile, in one click

`Settings ▸ Memory ▸ Older hardware ▸ Use the 2010 profile` writes these preferences (they apply
when you click **OK**):

| Preference | Value | Why |
|---|---|---|
| `memory.decoderCacheMb` | 256 MB | The decoded frames all decoders may keep. A gigabyte is a quarter of this machine's RAM. |
| `memory.frameCacheMb` | 256 MB | Monitors and thumbnails, down from 768 MB. |
| `memory.releaseFramesOnStop` | on | Decoded frames nobody is showing go back to the system when playback stops, instead of waiting for the next play. |
| `memory.ramReservedGb` | 2 GB | What LiteCraft promises to leave to the rest of the system. |
| `playback.previewQuality` | Quarter resolution | A ceiling on the monitors' Playback Resolution: a machine that cannot compose full resolution in real time still plays in sync. |
| `playback.draftDecode` | on | H.264 non-reference pictures skip deblocking while playing at half resolution or lower. Never used for exports, renders or a paused frame. |

The same values through the control channel or the CLI — for a script, a fresh install or a
`preferences.json` checked into a lab image:

```sh
litecraft-cli exec prefs.set key=memory.decoderCacheMb value=256
litecraft-cli exec prefs.set key=memory.frameCacheMb value=256
litecraft-cli exec prefs.set key=memory.releaseFramesOnStop value=true
litecraft-cli exec prefs.set key=memory.ramReservedGb value=2
litecraft-cli exec prefs.set key=playback.previewQuality value=quarter
litecraft-cli exec prefs.set key=playback.draftDecode value=true
```

Every key is also reachable from an agent over the [control channel](control-protocol.md) with
`{"command":"prefs.set","params":{"values":{"playback.previewQuality":"quarter"}}}`.

## The renderer: `--graphics software`

Preferences cannot change the graphics backend — the window is already open when they load — so
the renderer half of the profile is a start-up switch:

```sh
litecraft --graphics software
```

That asks for a software adapter (WARP on Windows, lavapipe/llvmpipe on Linux) and is the right
choice when the GPU driver is old, crashes, or draws a black picture. On a 2010 *GPU* (DX10,
GL 3.2) the ordinary `--graphics default` is usually better: LiteCraft's own CPU compositor takes
over automatically when the adapter cannot render the 16-bit float targets the GPU compositor
needs, and the UI keeps using the GPU for its own drawing.

The chosen mode is remembered for the next start. `Help ▸ System Compatibility Report` names what
the machine reported, including a software rasterizer when one is in use.

## Other switches worth knowing on a slow machine

* **Playback Resolution** (the value left of the transport buttons, or the monitor's menu):
  `1/4` or `1/8` while editing, `Full` right before you judge colour. `Settings ▸ Playback ▸
  Highest playback resolution` caps it so a stray click cannot raise it again.
* **Proxies** (`Settings ▸ Media`): generate 540p or 720p H.264 copies of the heavy clips for the
  edit and switch back to the originals for export. This is the single largest playback win on
  old hardware, at the cost of disk space and a one-off encode.
* **Panels you are not using** can be closed: every visible panel redraws, and the timeline,
  Effects Controls and mixer are the expensive ones.
* **Hardware decoding** (`Settings ▸ Playback`): on a 2010 GPU keep it `Auto`. First-generation
  Intel Quick Sync and early UVD are faster than the CPU's H.264 decoder but produce the
  occasional artefact; `Off` is a valid answer if the picture looks wrong.
* **`LITECRAFT_CPU_COMPOSITE=1`** turns the GPU compositor off entirely (also from the
  environment), which is what to try when previews are corrupt rather than merely slow.

## What was changed for this, and what was already there

Already in the engine before the 2010 work, and still relied on:

* **Positional media reads.** No file is loaded whole; the decoder reads its index once and single
  samples after.
* **A pool of decoders.** Four live caches at most, a hard cap of eight, and a plane pool that
  recycles frame buffers instead of allocating them per frame.
* **RAM-scaled budgets.** At start-up the decoded-frame budget is set from physical RAM: 1 GB
  below 14 GB, 1.5 GB at 14 GB, 2.5 GB at 30 GB. A 4 GB machine therefore starts at 1 GB, and the
  `memory.decoderCacheMb` ceiling is what brings it down to 256 MB.
* **A CPU compositor** that renders the same frames as the GPU one, used automatically when the
  adapter is a software rasterizer or cannot blend 16-bit float targets.

Added for 2010 hardware:

* `memory.decoderCacheMb` — a decoder-cache ceiling that survives a restart (`0` keeps the
  RAM-scaled automatic value). It calls into the same pool the platform layer sets up at start-up.
* `memory.frameCacheMb` — already existed; the profile simply lowers it.
* `memory.releaseFramesOnStop` — hands the idle decoder caches and the plane pool back to the
  system when playback stops.
* `playback.previewQuality` — a ceiling on the monitors' playback resolution, applied per frame in
  the monitor's own resolution choice.
* The **2010 profile** button that sets all of them together, plus the documentation on this page.

## Build flags for old CPUs

The published binaries are built for the generic `x86-64` baseline on purpose (SSE2 only): they
run on any 2010 CPU, including early Athlon 64s and Core 2s. Do **not** build release artifacts with `RUSTFLAGS="-C target-cpu=native"` — the binary
then crashes with "illegal instruction" on every machine but the one that built it.

If you build for a known fleet (every machine Nehalem or newer), `-C target-cpu=x86-64-v2` is
safe from 2009 onwards and lets the optimizer use SSE4.2:

```sh
RUSTFLAGS="-C target-cpu=x86-64-v2" cargo build --profile dist -p litecraft
```

`[profile.dist]` (fat LTO, one codegen unit, stripped debug info) is what the Build workflow uses;
`docs/build-performance.md` explains the profiles and the CI pipeline.
