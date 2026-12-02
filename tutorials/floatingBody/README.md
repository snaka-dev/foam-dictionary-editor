## Changes from upstream

Both cases and the `Allrun`/`Allrun.pre`/`Allclean` scripts are redistributed
**unmodified** from the upstream tutorial
(`multiphase/overInterDyMFoam/floatingBody`, OpenFOAM v2512); no dictionary
entries have been changed.

| Sub-case        | Role                                                                 |
|-----------------|----------------------------------------------------------------------|
| `background/`   | The main case: fields, solver settings and the run                   |
| `floatingBody/` | Mesh only: the overset mesh around the body, merged into `background` |

## Why it is bundled

It is an overset set-up in its usual shape, two cases joined by one line of
`background/Allrun.pre`:

    runApplication mergeMeshes . ../floatingBody -overwrite

Open either case in FoDE and the **Related Cases** button beside the case name
offers the other; **Duplicate Case Group…** copies both, with these scripts, so
that the relative path still leads somewhere. Both cases have a
`blockMeshDict`, and neither needs anything from the OpenFOAM installation's
tutorial tree.

## Running it

It is a real 3-D case and not a quick one: 448,000 background cells plus an overset mesh cut from a 72,000-cell block,
`endTime 10`, on a single processor as shipped. `background/Allrun` starts with `canCompile || exit 0`, because the
case uses dynamic code. Nothing in FoDE needs it to have been run: the
dictionaries, the switching and the group copy all work on the case as it is.
Copy the group somewhere of your own before running it.
