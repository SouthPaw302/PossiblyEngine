# Human-centered PossiblyEngine GUI
## Evidence base
- Nielsen Norman Group, Ten Usability Heuristics: https://www.nngroup.com/articles/ten-usability-heuristics/
- NN/g, Complex Applications: https://www.nngroup.com/articles/usability-heuristics-complex-applications/
- Direct manipulation, Oxford Introduction to Human-Computer Interaction: https://academic.oup.com/book/60808/chapter/529002273
- Integrated visualization systematic review: https://www.jmir.org/2024//e58088/
- W3C WCAG 2.2: https://www.w3.org/TR/WCAG22/
These are design guidelines and testable hypotheses, not evidence that this particular interface is usable.
## Design
Primary mental model: choose a world, observe, compare, discover. Browser scene gets the largest area; destination buttons use recognizable domain names; one prominent reading action; optional clearly synthetic example uses the currently selected candidate, never fabricated empirical data. The current count and consequence of a reading are written in plain language. Error/contradiction invites undo, no dead end. Measurements remain inspectable in a collapsed list; scientific evidence and information-gain scores remain in the notebook. Existing labs remain under Research tools. Godot retains domain and movement controls, hides inactive mission/record controls, groups camera and cinematic functions under More tools, and supports previous/next inverse candidates. Godot authoring remains in web for now.
## Acceptance gates
Automated: all legacy routes reachable, browser keyboard orbit/reset and pointer controls, touch-size targets, small-width overflow checks, solver-state handoff, measurement changes and rollback, no raw evidence overwritten. Browser and Godot smoke screenshots retained. Manual: observe at least five representative novice users without teaching internal terminology; ask them to open a space, apply one reading, explain the remaining count, undo, compare another candidate and find the evidence. Measure completion, errors, time, comprehension, and subjective confidence; target four of five unassisted per task as initial small-sample design goal, not statistical proof. Test keyboard-only, contrast, zoom, reduced-motion and screen-reader alternatives; no WCAG conformance claim until audited. Real scientific data and high-definition assets remain separate render pipeline tasks.
## Design debt
No empirical user study completed. Godot still has limited native accessibility support and a compact toolbar; real-device/mobile testing outstanding. Advanced render assets and calibrated physical inverse models are not completed by styling changes.
