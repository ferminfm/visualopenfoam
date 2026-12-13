# Scientific Semantics

VisualOpenFOAM never infers physical meaning from a field name alone. A case
context must confirm phase meaning, complement derivation, velocity meaning,
dimensions, units, pressure convention, masks, thresholds, iso-values, planes,
streamline settings, and native-time selection. Ambiguity exits with code `5`.

## Two-phase example

Suppose a case explicitly confirms the following declarations.

- `alpha.water` is liquid volume fraction.
- `1-alpha.water` is a derived gas-volume-fraction complement, not a separately
  solved gas field.
- `U` is mixture velocity; it must not be labeled gas or liquid velocity.
- Default reproducibility masks are liquid-rich `alpha.water >= 0.9`, gas-rich
  `alpha.water <= 0.1`, and interface band `0.1 < alpha.water < 0.9`. These are
  parameters, not physical phase boundaries.
- An `alpha.water=0.5` contour is an interface reconstruction of a diffuse VOF
  field. Visual smoothing adds no CFD resolution.
- Streamlines integrate one instantaneous mixture-velocity snapshot. Seed
  conditioning does not turn them into phase velocity, pathlines, or particle
  trajectories.
- Pressure remains blocked until dimensions, reference, gravity, density
  treatment, and conversion convention are verified.
- Vorticity and Q criterion remain conditional on a documented gradient scheme,
  units, derivative-noise assessment, and sensitivity checks.

Field names are examples. Other cases must provide
their own explicit semantics.

## Time

Only exact native solver states may represent CFD time. A representative subset
must contain at least eight exact native times spanning early, developing, and
late states unless a case has fewer. Camera interpolation may be smooth, but CFD
fields may only hold, cut, or switch at disclosed native states.

## Additional provenance needed for computed products

Record source fields, exact calculation, units or units gate, mask/plane/seed or
iso-value, native times, sampling and color parameters, public label,
limitations, source/output paths, checksums, and backend/software versions.
