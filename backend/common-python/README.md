# Common Python

This directory is the git source of truth for shared Python used by PSYPACT.

Copied files live in origin directories:

- `cosmetology-app/` — copies from `backend/cosmetology-app`
- `compact-connect/` — copies from `backend/compact-connect`

Uncopied shared modules stay at this root, including `common_lambdas/__init__.py` and `common_lambdas/schema/license.py`.

`bin/assemble_runtime.py` merges those trees into the gitignored `.assembled/` directory. That assembled tree is the runtime layout:

- `.assembled/common_lambdas/` — common layer
- `.assembled/lambdas/` — copied lambda packages PSYPACT deploys
- `.assembled/lambdas/common/tests/resources/` — Cosmetology fixtures plus the Compact Connect military fixture, so copied lambda tests keep their `../common/tests/resources` paths

PsyPact is currently the only consumer. Do not commit `common_lambdas` under `psypact-app/lambdas/`. At CDK synth, `PythonCommonLayerVersions(include_shared_python=True)` copies the assembled `common_lambdas/` into `lambdas/python/common/` so the common Lambda layer can bundle it. That copy is gitignored.

PsyPact tests import `common_lambdas` by putting `.assembled/` on `sys.path` (the same approach used for `common-cdk`). Run `bin/assemble_runtime.py` before those tests if `.assembled/` is missing.

## Package build

`bin/build_and_install.sh` assembles `.assembled/`, builds the `common-lambdas` `0.1.0` wheel and sdist into gitignored `dist/`, and installs that wheel. The wheel and sdist contain the assembled runtime layout only:

- import packages `common_lambdas`, `common_test`, and `common_smoke_test`
- `common_lambdas_paths`, which returns installed `lambdas/` and fixture paths
- `lambdas/` package data, including `lambdas/common/tests/resources/`

Origin directories stay git source layout. They are not import roots. The build backend assembles before packaging, so `python -m build` and a later sdist produce the same installed files as the local wheel. PSYPACT still imports the assembled source tree until the library pin lands.

Copied-file drift vs Cosmetology/JCC sources is checked by the tests in `copy_sync_tests/` (see that directory's README). Treat those copies like a semantically versioned package: do not change a file unless the change is backwards compatible with existing usages. Each backend project's `bin/run_tests.sh` and CodePipeline synth run the copy-sync suite.
