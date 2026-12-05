# Building LiteCraft fast

LiteCraft is a large Rust workspace: 36 crates, ~440k lines, and a dependency graph that pulls
the egui family, `wgpu`/`naga`, our codecs (`craft-video`, `craft-audio`) and the GPU compositor.
Optimising "the build" therefore means two different things, and this file covers both:

1. **the artifact** — the binary we ship should be as fast and as small as the optimiser allows;
2. **the pipeline** — CI should turn a push into installable binaries without rebuilding the
   world on every run.

## 1. Profiles

| Profile | Use | LTO | codegen-units | debug info |
|---|---|---|---|---|
| `dev` | day-to-day editing of the code | none | 256 | line tables |
| `release` | local A/B performance work | thin | 1 | full (crash logs stay symbolized) |
| `dist` | the artifacts we publish | fat | 1 | stripped (`debuginfo`) |

```sh
cargo build --release -p litecraft   # fast to link, near-dist speed
cargo build --profile dist -p litecraft   # what CI uploads
```

`dev` deliberately optimises dependencies and the codec hot loops (`opt-level = 3` for
`litecraft-dng`, `craft-audio`, `craft-video` and `litecraft-audio-dsp`): tests that decode
real bitstreams are minutes slower without it, and the editor itself stays cheap to rebuild at
`opt-level = 1`.

`dist` is `release` with full cross-crate LTO; it costs several minutes of link time and a lot
of RAM, which is why local iteration stays on `release` and only the Build workflow pays for it.

## 2. Compilation throughput in CI

* **One shared target directory per job family.** `Swatinem/rust-cache` with a fixed
  `shared-key` (`linux-build`, `linux-test`, `windows-build`, …) keeps the compiled
  dependencies around between runs; a fork's cache is scoped to its own repository, so the
  keys only have to distinguish the *kinds* of build.
* **`CARGO_INCREMENTAL=0` in CI.** Incremental artifacts are large, never reused between
  runners and slow every compile down by 5–10 %; CI always builds from scratch.
* **Split jobs, not one mega-job.** Lint, tests, wasm and the three package legs run in
  parallel. The lint job caches the same dependency set as the test job, so clippy is usually
  the first thing to go green.
* **`.cargo/config.toml` can add linker flags per machine** (for example `lld` or `mold` on
  Linux) without committing anything that only works on one host; CI does not need them, but a
  developer machine can use them freely.
* **Release-only work is skipped on branch pushes when it does not help.** A full LTO build of
  every platform on every commit doubles minutes for no benefit: `build.yml` uses `dist` for
  artifacts (needed once per push), and `ci.yml` never runs LTO at all.

### Estimated wall time on a standard 4-vCPU runner

| Job | Cold | Warm cache |
|---|---|---|
| `ci.yml` lint (fmt + clippy) | 35–45 min | 8–12 min |
| `ci.yml` test (nextest) | 40–60 min | 12–20 min |
| `ci.yml` wasm check | 15–20 min | 4–6 min |
| `build.yml` Linux AppImage | 45–70 min | 15–25 min |
| `build.yml` Windows ZIP | 40–60 min | 12–20 min |

The numbers are for the standard `ubuntu-22.04`/`windows-latest` runners; a self-hosted runner
with a warm cargo cache cuts the warm column to single-digit minutes.

## 3. Runtime optimisation already in the code

These are the properties the fork inherits from FilmCraft and must not regress:

* **Copies are borrowed, not cloned.** A sequence borrowed from the project snapshot is
  copied only when the project changes; timeline redraws do not clone clips or effects.
* **Decoders are pooled.** At most 4 live decoder caches, a 1 GiB frame budget and a plane pool
  keep twelve clips on a timeline from taking 12 GB of RSS (`decode.liveDecoders`,
  `decode.cacheMB`, `decode.planesReused` in `perf.stats`).
* **Media reads are positional.** Containers read their index once and single samples after;
  no file is loaded whole (desktop `FileReader` and the browser's chunked `BlobReader`).
* **GPU compositing in linear light** with a CPU fallback; hardware decode/encode is used where
  the platform has it.
* **The audio clock is the playback master**, so playback never drifts from the mix.

Read the numbers and the methodology in [`docs/performance.md`](performance.md); the bench
harness is `cargo xtask bench`, and `perf.stats` (control channel) gives live counters.

## 4. Measuring a change

```sh
cargo xtask bench                        # writes target/bench/bench-<label>.json/.md
cargo xtask bench --label before         # name the run
```

Always compare the same profile, on the same machine, with the load average noted: fps and
seek latency swing with background load, while CPU time per frame, samples decoded and peak RSS
are stable enough to trust.
