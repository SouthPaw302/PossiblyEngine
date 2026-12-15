# Master application roadmap (December 2026)
This is the current application roadmap, not a renumbering of the historical research evidence.
1. Research inventory — verified.
2. Mathematical constraints — verified.
3. State and evidence — verified.
4. CPU/distributed research — verified.
5. Domain adapters — verified.
6. Native/Web Godot — verified.
7. GodRender bridge — verified.
8. Gaia DR3/DR4 intake — verified.
9. Roman commissioning and L4 intake — verified.
10. Unified baseline — verified: 23 layers, 17,534 rows in run 48909543783.
11. Partition recovery/index — verified, 16/16 tiles and 32,768 records in run 48923001451.
12. Interactive stellar flight — verified in same run.
13. Persistent scientific store — verified: 39 layers, 50,302 rows, 104 evidence objects (run 48925818299). Private checkpoint run 48926596944 transferred to owner-only Google Drive and archive SHA-256 matched on Drive. Automatic unattended synchronization remains optional.
14. All 12 Gaia base regions per release and hierarchical pagination — verified in run 48932762205: 47 layers, 66,686 rows, 49,152 tiled Gaia records, 72 pages and 120 evidence objects; owner-only Drive checkpoint SHA-256 verified.
15. Expanded Gaia/Roman catalogues — verified in run 48939885040: 73 layers, 123,978 records, 98,304 tiled Gaia records, 12,126 Roman detections, 172 evidence objects; multipart owner-only Drive backup verified.
16. Cross-catalogue integration — verified in run 48946502242: 20,423 queried records, 2,512 angular candidates, local API and guide verified, private evidence checksum matched in Drive.
17. Stellar reconstruction — verified in private run 49467983564: 100,352 Gaia records, 100,323 absolute magnitudes, 177 measured colors; API, cinema input and streaming qualified; owner-only Drive evidence SHA-256 verified. Time animation not qualified.
18. Shared possibility-space access — synthetic browser/Godot handoff verified in godot-web job 152290773271 (including inverse artifact); empirical catalogue restoration job still fails. Usability redesign submitted; fresh graphical tests pending.
19. Inverse reconstruction kernel — promote original finite/continuous solvers into a shared typed reconstruction pipeline; preserve admissible alternatives, unknowns and contradictions. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
20. Interactive constraint authoring — exact and uncertain observations, undo, contradiction diagnostics and candidate comparison; distinguish assumptions from measurements. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
21. Measurement planning — rank informative next observations using bounded, model-conditional information gain; independently verify search coverage. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
22. Stellar and planetary possibility spaces — apply observation constraints to alternative stellar distances, motion and orbital configurations, not just catalogue selection. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
23. Earth and geological reconstruction — alternative surfaces consistent with sampled elevations and fossil age constraints; preserve source datum, holes and uncertainty. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
24. Molecular, biological and artifact inverse reconstruction — admissible structural alternatives; explicit data gaps, no invented bonds, phylogeny or material identification. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
25. Mathematical world generation — parameterized domains, numerical forward models and verification of candidate states; preserve historical synthetic experiments. — bounded synthetic model tranche submitted; empirical/continuous extensions and qualification remain pending.
26. Shared high-definition render pipeline — shared 2K generated albedo/normal/roughness maps, GPU-resident WebGL geometry, native Godot surface material, 1080p GodRender capture and QC submitted; validation pending. Atmospheric physics, advanced LOD and richer assets remain future refinements.
27. Navigable alternatives and discovery — stable candidate identities, verified reference replay, linked-camera WebGL comparison, Godot reference navigation and evidence membership checks submitted; qualification pending.
28. Scientific notebook — original observations, assumptions, candidate and solver receipts, render lineage.
29. Distributed possibility search — NeuralMesh authenticated workers, disjoint coverage, reconciliation, failure recovery and independent solver verification.
30. Scientific reasoning — Nemotron and other qualified models propose constraints/observations, not authoritative facts.
31. Scientific companion — guide tied to selected admissible state and evidence, with local fallback.
32. Possibility-engine intelligence — adaptive selection of solvers, proposal generation and measurement planning, with rigorous acceptance tests.
33. Full-stack integration — reuse existing repositories and retained scientific checkpoints; distinguish measured and generated geometry.
34. Performance and usability — desktop/mobile, scene streaming, visual quality and end-to-end latency.
35. Deployment and rights review — consolidated release on Vercel; restricted raw science remains owner-authorized and private.

## Reordering rationale
Steps 1–17 and all historical evidence are retained. Previous 18–27 tranche passed seven-domain API checks in run 49467983564 but is not a completed inverse-reconstruction or graphical qualification. Its evidence and original numbering are archived in [ROADMAP_DECEMBER_ORIGINAL.md](ROADMAP_DECEMBER_ORIGINAL.md). Legacy restore and Godot regression failures are not erased. Prior Step 32 intent is promoted to 19–25, 29 and 32. Rendering is an independent consumer of solver states, never a source of evidence by default. No claim that all physical reality is enumerable.

## Human-centered interface requirement
The [HCI design record](GUI_DESIGN.md) governs both interfaces and the Step 26–35 usability gates. Scene-first layout, contextual controls, readable status, explicit synthetic/empirical labels, reversible actions and advanced research on demand. Keep all existing functions and receipts. Automated smoke checks are not user research or WCAG certification.

Step 26 follow-up: finite inverse and legacy solver workflows passed at 967d24e; Godot export failed due to texture filter enum, corrected in Step 27. Historical catalogue restoration still unresolved.
