# Vercel Services deployment preparation

Branch only; based on the isolated computational artifact analysis branch. No production deployment, merge, public scientific dataset, or license authorization. This is a routing smoke scaffold, not a functioning browser port.

## Layout
- Root vercel.json: current Services syntax; two independent builds on one domain.
- services/web: Vite static browser shell; catch-all route.
- services/engine: FastAPI health endpoint /api/health; original URL prefix preserved.
- navigator/: existing native Godot application, unchanged.
- possibly/: existing Python implementation, unchanged.

## Deployment gates
1. Confirm Services beta access and import this repository/branch with the project root set to repository root. Do not assign production domains. Review owner's example configuration if supplied.
2. Review and lock Node/Python dependencies; run dependency audit and clean builds. Test locally with vercel dev -L, then create an approved preview.
3. Verify GET / and GET /api/health; ensure unknown API paths return 404 and no upload/mutation/compute endpoints are exposed.
4. Build browser Navigator using web graphics or a compatible Godot web export; replace native OS.execute calls with typed HTTP requests. Native Godot subprocess and local SQLite cannot be directly used in browser/serverless. Reuse existing solver, evidence, and artifact modules via a reviewed shared-package/staging mechanism, not duplicated implementations.
5. Add bounded stateless compute adapters, input limits, rate limiting, authentication and authorization before exposing scientific operations; test parity with native fixtures. Keep local evidence by default; durable multi-user storage requires explicit design and approval. Long-running rendering/compute stays with authorized external workers. No public image upload until rights, retention and security are reviewed.
6. Review release holds in docs/RELEASE_CANDIDATE.md. No redistribution of Gaia, other restricted data, or Tilma images. Confirm project licensing and security before public release.
7. Validate browser/mobile GUI, scientific receipts, resource budgets, and protected preview; obtain approval before production.

No build or Vercel runtime test has been performed by this scaffold commit. Health is explicitly labeled scaffold, not scientific service readiness.
