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
26. Shared HD rendering — native 1080p GodRender and shared 2K map workflow passed 49474720980; actual empirical catalogue cinema passed 49474721065. Advanced atmospheric physics, LOD and human review remain.
27. Alternative navigation — finite identity/comparison tests passed 49474721015; browser test reached inverse handoff then timed out returning from Godot. Return-route test correction submitted.
28. Verified synthetic notebook — persistent browser storage, export/import and exact state replay submitted.
29. Distributed search — 20 workers and independent reconciliation passed run 49476151786, 242 visited/14 admitted. Existing cabin auto-mode connection corrected; live conversational qualification separately pending.
30. Nemotron — extend existing pinned real CPU guide workflow with verified inverse proposals; pending.
31. Scientific companion — state-bound guide, optional verified local model and remote synthetic mesh proposal submitted.
32. Adaptive intelligence — conditional information-gain action selection and verified proposals submitted; no automatic evidence changes.
33. Full-stack integration — shared runtime status, existing scientific database and rendering/AI bridges retained; integrated qualification pending.
34. Performance and usability — coalesced rendering, keyboard/mobile regression and notebook GUI submitted; real-device and human review pending.
35. Release candidate on main — existing Vercel configuration retained. Production deployment and all gates not yet verified.

## Reordering rationale
Steps 1–17 and all historical evidence are retained. Previous 18–27 tranche passed seven-domain API checks in run 49467983564 but is not a completed inverse-reconstruction or graphical qualification. Its evidence and original numbering are archived in [ROADMAP_DECEMBER_ORIGINAL.md](ROADMAP_DECEMBER_ORIGINAL.md). Legacy restore and Godot regression failures are not erased. Prior Step 32 intent is promoted to 19–25, 29 and 32. Rendering is an independent consumer of solver states, never a source of evidence by default. No claim that all physical reality is enumerable.

## Human-centered interface requirement
The [HCI design record](GUI_DESIGN.md) governs both interfaces and the Step 26–35 usability gates. Scene-first layout, contextual controls, readable status, explicit synthetic/empirical labels, reversible actions and advanced research on demand. Keep all existing functions and receipts. Automated smoke checks are not user research or WCAG certification.

Step 26 follow-up: finite inverse and legacy solver workflows passed at 967d24e; Godot export failed due to texture filter enum, corrected in Step 27. Historical catalogue restoration still unresolved.

Steps 19–25 bounded finite reconstruction and full solver tests passed at 967d24e. Empirical and continuous physical reconstruction extensions remain open. See RELEASE_QUALIFICATION.md for final gates.
