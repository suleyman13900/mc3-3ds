# Work queue

Status: 2026-12-10

1. **DONE** — Confirm the project builds and tests pass. Exact commands and
   results are in `notes/DECISIONS.md`.
2. **DONE** — Survey readable city and vehicle `.mesh` resources in the local
   DAVE archive with `tools/survey_dave_meshes.py`. All 298 archived `.mesh`
   resources parse as readable text, but there are no `.mesh` paths in the
   city folders. All three city `.graph` resources are readable ASCII text.
3. **IN PROGRESS** — Decode one original San Diego road block by tracing the
   binary `.psppck` records; the survey found no city text meshes.
4. **PENDING** — Render the taxi with original UVs and texture.
5. **PENDING** — Put the taxi and decoded road into one scene with a follow
   camera.
6. **PENDING** — Add ground and wall collision with host tests.
7. **PENDING** — Add a simple checkpoint race loop.
8. **BLOCKED: HARDWARE REQUIRED** — Measure frame time and memory on an Old
   3DS. Hardware access and a person to launch the build are required; see
   `notes/FOR_ME.md`. Continue software-side work on the preceding items.

Original game assets are read-only and local. Do not commit extracted or
converted copyrighted game content. Do not describe the port as playable or
publish a release CIA until the combined original-content gameplay scene is
verified on target hardware.
