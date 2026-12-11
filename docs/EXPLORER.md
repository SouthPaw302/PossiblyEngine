# Standalone Godot Explorer

The root of the web build opens `/godot/index.html` directly. The previous browser workbench is retained at `/?legacy=1`. The same Godot navigator, Python evidence engine and solver are used; standalone native controls call the existing game, atlas, orbit, wave and guide endpoints. No iframe is used in the standalone application.

## Research data

Gaia runner receipts alone do not provision the game. On an authorized **local noncommercial** research machine from the repository root:

```sh
python -m pip install -r requirements.txt
python -m tools.provision_gaia --acknowledge-noncommercial-research
# build with (cd services/web && npm install && npm run build:full)
python -m tools.serve_game
```

Open http://127.0.0.1:4173. The default directory is out/catalogues; set POSSIBLY_CATALOGUE_DIR for another directory. Refresh scientific data, select Gaia DR3 or DR4, choose a record and inspect the notebook. Actual archive responses, SHA-256 validation, source IDs and units are preserved. The intake remains bounded, not a full Gaia census. No data is embedded in a public build or fetched automatically; a failed query is not replaced by synthetic stars. Do not expose research-only local data to a public host without distribution review.

## Scope

Native standalone shell is submitted for browser validation, not a verified visual release. Existing advanced math and research-job controls remain in the legacy workbench. Native guide depends on configured service or runner and may use the existing retrieved field-guide fallback. No claim of new model training or GodRender asset integration.
