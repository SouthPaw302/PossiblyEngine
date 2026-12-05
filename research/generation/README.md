# Step 17 — constraint-guided image generation

The image navigator is an inverse problem: given observations y = A(x), search for compatible images, preserve ambiguity, and reject impossible constraints within an explicit grammar. Reuses Step 5's inverse-render concept and Steps 8/15 exact constraints and proposal-only policy. No copied third-party engine or private assets. 32×32 RGB bounded experiment, not a photorealistic renderer.

## Backend research and disposition

- [DDPM checkpoint](https://huggingface.co/google/ddpm-cifar10-32/tree/f77b74ade923236dca60b4a3d8d8a15432d61a35): 143 MB safetensors, published SHA-256 1558dbe3fb093b0857d473e376b711eeda1b186c557be5e85b3a56300cd49f0f, pinned card Apache-2.0. Chosen for a real CPU diffusion inference experiment. Use only safetensors and built-in Diffusers UNet2DModel; no remote code or pickle. Record exact support hashes and card declaration; model and generated output deployment review remains open. CIFAR-10 natural-image prior is out of domain for synthetic geometry. No text conditioning.
- [Diffusion Posterior Sampling](https://github.com/dps2022/diffusion-posterior-sampling): gradient-based inverse problem research; not executing original implementation, not calling our projected DDIM method DPS or exact posterior sampling. Candidate for later architecture comparison if resource and domain justify it.
- ControlNet: structural conditioning research candidate, needs compatible base checkpoint and independent measurement/constraint verification. Not installed or evaluated in this CPU tranche.
- [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2): Small declared Apache-2.0, larger variants different terms. Relative depth prior, not a physical depth measurement or generator. Hold for domain-specific validation.
- TripoSR/TRELLIS: image-to-3D proposals rather than guaranteed inverse geometry; deferred exact revision, terms and GPU/resource verification. Do not download or treat as validated.

## Fixed comparison

Enumerate 36 procedural states. Sparse measured RGB pixels identify exactly one; left-half observation leaves three states; impossible pixel yields none in the declared grammar. Exact search enumerates all compatible images and never selects arbitrary truth for ambiguous state. Two independent seeded CPU diffusion jobs, 32-step DDIM with and without known-pixel conditioning during denoising. Both receive identical noise per seed/case. Save raw and final projected PNGs; compare raw known-pixel error before projection, final known-pixel violations, unknown-region error against synthetic truth (not an objective for ambiguous cases), nearest admissible grammar image error, actual grammar admission, wall-time and process peak RSS. Reject inconsistent case before neural inference. Projection guarantees observed pixel equality by construction but not validity of unseen geometry. Do not hide generated samples or interpret approximate nearest state as exact. Candidate hashes, observation hashes, model digests, CPU profile and dependency inventory retained. PyTorch CPU and Diffusers profile is new and needs deployment-specific vulnerability/license review; no weights shipped.

Status: submitted experiment, pending actual runner results. Step 17 stays open until three workers and aggregate verify. Step 18 not started.
