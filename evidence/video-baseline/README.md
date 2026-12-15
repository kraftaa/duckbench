# Walking-versus-roller video

This is a native MuJoCo split-screen rendering of the official public
Microduck walking and roller configurations.

## Conditions

- Upstream revision: `a0d6bdcb515a73dbcae72ef6b5d281f18cf5da7d`
- Commanded forward speed: 0.25 m/s for both configurations
- Trial duration: 2.5 s after a 2 s settle phase
- Physics timestep: 0.005 s
- Policy frequency: 50 Hz
- Video: 25 fps, 1280 × 360, H.264
- Camera: identical fixed view in both panels
- Track markers: visual-only, spaced 0.5 m apart, with collisions disabled

## Files

- `walk-vs-roll.json`: trial results, asset hashes, and runtime provenance

Running `duckbench render-video` also creates a local split-screen MP4 and PNG
poster. Those generated media files are intentionally ignored by Git and
should be uploaded directly to the target publishing platform.

The video demonstrates native simulation behavior only. It does not establish
physical-robot performance or numerical parity with the official browser's
WebAssembly runtime.
