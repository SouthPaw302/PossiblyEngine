# Step 27 — Virtual Navigator native interface

Run from repository root with Python 3.12, NumPy 1.26.4 and Godot 4.4.1:
```sh
python -m pip install numpy==1.26.4
godot --path navigator
```
Set POSSIBLY_PYTHON to an absolute Python executable if needed. Set POSSIBLY_NAV_DB to a local database path; default Godot user data directory. The native Godot application launches the bounded Python bridge synchronously using an absolute repository-relative launcher and structured arguments, never a shell expression. Python owns all evidence/solver operations. Local trusted app only, no remote server or login. Read-only presentation/camera and candidate preview; explicit user action appends synthetic observations, with source digest, origin, uncertainty and parent snapshot.

Three-panel layout: domain and evidence controls, native 3D viewport, candidate list and inspector with snapshot IDs, provenance, solver proof and coverage. Terrain reuses Step 23 integer generator: 64 seeds, three height observations and a 32x32 preview mesh. Stellar field uses seven synthetic authored markers in labelled parsec coordinates; not actual HYG data. Step 28 connects actual astronomy catalogues. Exact and Gaussian observation inputs; contradictory observations are retained; invalid requests display errors. Full and limited search, candidate selection, orbital camera and zoom, history dropdown and undo. Switching domains remembers current snapshot within session. Timeline is evidence history, not physical-time propagation; no fabricated star motion. Database history persists but automatic session-head restoration across launches is not implemented. GodRender cinematic export remains optional and not wired here.

CI exercises Python bridge, actual graphical native engine with Mesa software GL under Xvfb, emitted GUI control signals for candidate/camera/partial/full/add/contradiction/undo/domain/unique actions, four PNG captures and independent SQLite/receipt replay. This is scripted GUI interaction, not manual usability acceptance or a browser/native executable package. No full application security, release license clearance, physical dynamics or real-star data claim. No new Gaia access. Step 28 not initiated.

Status: VERIFIED run 48255132502. Four native graphical captures, six bridge tests, interaction and 15-record audit; see docs/evidence/step-27.md. Step 28 adds scientific catalogue support.

First native run 48253785028: five Python tests passed and software OpenGL initialized, but initial bridge returned no valid JSON. The process working-directory hypothesis is addressed by an absolute launcher that inserts the resolved repository root into sys.path, tested from an unrelated working directory. Capture stderr and exit code on bridge errors; use dummy audio in headless CI. Exact root cause not confirmed by first run because stderr was not retained. Native verification still required.
