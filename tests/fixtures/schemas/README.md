# Schema coverage fixtures

Real OpenFOAM dictionaries, copied unmodified from the tutorials shipped with
OpenCFD v2606 (`/usr/lib/openfoam/openfoam2606/tutorials`), except where the
fork column says otherwise:

| fixture | fork | source |
|---|---|---|
| `fvSchemes`, `fvSolution`, `controlDict`, `blockMeshDict`, `turbulenceProperties` | OpenCFD v2606 | `incompressible/simpleFoam/pitzDaily` |
| `snappyHexMeshDict` | OpenCFD v2606 | `incompressible/pisoFoam/LES/motorBike/motorBike` |
| `transportProperties` | OpenCFD v2606 | `incompressible/nonNewtonianIcoFoam/offsetCylinder` |
| `physicalProperties` | **Foundation 14** | `incompressibleFluid/moodyChart` |
| `decomposeParDict` | OpenCFD v2606 | `incompressible/adjointOptimisationFoam/topologyOptimisation/monoFluidAero/turbulent/1_Inlet_2_Outlet/porosityBased/linear/losses/reEval` — the classic layout with every `<method>Coeffs` block written out |
| `g` | OpenCFD v2606 | `multiphase/interFoam/laminar/damBreak/damBreak` |
| `topoSetDict` | OpenCFD v2606 | `incompressible/adjointOptimisationFoam/topologyOptimisation/monoFluidAero/laminar/3DBox/losses` — source parameters both beside `source` and in `sourceInfo` |
| `setFieldsDict` | OpenCFD v2606 | `multiphase/overInterDyMFoam/floatingBodyWithSpring/background` — cell and face regions |
| `createPatchDict` | OpenCFD v2606 | `incompressible/pimpleFoam/RAS/propeller` — a cyclicAMI pair from patches, two patches from face sets |
| `createBafflesDict` | **Foundation 14** | `multicomponentFluid/filter` — two faceZone selections in the `owner`/`neighbour` spelling Foundation 10 introduced |
| `fvConstraints` | **Foundation 14** | `fluid/angledDuctExplicitFixedCoeff` — limitPressure, fixedTemperature and fixedValue |
| `surfaceFeatureExtractDict` | OpenCFD v2606 | `heatTransfer/chtMultiRegionFoam/snappyMultiRegionHeater` — still carries `writeFeatureEdgeMesh`, which nothing reads |
| `surfaceFeaturesDict` | **Foundation 14** | `mesh/snappyHexMesh/pipe` — two named surface sets, one with `closeness` |
| `refineMeshDict` | OpenCFD v2606 | `multiphase/cavitatingFoam/LES/throttle3D` — the `tan1`/`tan2` spelling, plus a `tan3` nothing reads |
| `regionProperties` | OpenCFD v2606 | `heatTransfer/chtMultiRegionFoam/multiRegionHeater` |
| `extrudeMeshDict` | OpenCFD v2606 | `compressible/overRhoSimpleFoam/hotCylinder/cylinderMesh` — a coefficient dictionary for every model, and a `planeCoeffs` OpenCFD never reads |

`fvConstraints` has to come from Foundation too: OpenCFD has no such file,
its constraints living in `fvOptions`. So does `surfaceFeaturesDict`, the
dictionary of Foundation's `surfaceFeatures`; OpenCFD kept
`surfaceFeatureExtract` and its `surfaceFeatureExtractDict`.

`physicalProperties` has to come from Foundation, because OpenCFD has no such
file: Foundation renamed `constant/transportProperties` to
`constant/physicalProperties` at v10 and moved the non-Newtonian viscosity
models into the momentum-transport tree at the same time, so the two files are
not the same dictionary under two names. The pair is what makes that visible —
`transportProperties` selects `CrossPowerLaw` and carries its coefficients,
while `physicalProperties` carries `viscosityModel constant;` and `nu`.

They are here so `test_schema_coverage.py` can measure schema coverage against
genuine dictionaries without assuming an OpenFOAM installation is present. Keep
them byte-identical to upstream — the point is that they are not curated to fit
the schema. `snappyHexMeshDict` in particular still contains `minFlatness`,
the key OpenFOAM silently ignores, which is exactly what one of the tests
asserts we warn about.

These are verbatim OpenFOAM tutorial dictionaries, licensed GPL-3.0-or-later.
Most were taken from the OpenCFD (openfoam.com) distribution, so OpenCFD Ltd
holds the copyright in those; `physicalProperties`, `createBafflesDict`,
`fvConstraints` and `surfaceFeaturesDict` come from the OpenFOAM Foundation (openfoam.org) distribution
and are held by the OpenFOAM Foundation.
Note that this is specific to *these* files.
Upstream material elsewhere in this repository is held by several parties;
`THIRD-PARTY.md` records who holds what, generated from the sources rather
than assumed.
