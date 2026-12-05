//! Golden-image tests for LiteCraft's renderer (test-only crate; the library is empty).
//!
//! `tests/golden.rs` builds small procedural projects (no media files), renders one frame of each
//! through the CPU reference compositor (`litecraft-render`) and compares it with a committed PNG
//! in `goldens/` using `litecraft_testkit::golden`. The same scenes are composited on the GPU
//! (`litecraft-gpu`) when an adapter is available and compared with the CPU result.
//!
//! Regenerate references with `LITECRAFT_BLESS=1 cargo test -p litecraft-golden`.
