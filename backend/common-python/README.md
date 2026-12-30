# Common Python

This directory is the git source of truth for shared Python used by PSYPACT.

Copied files live in origin directories:

- `cosmetology-app/` — copies from `backend/cosmetology-app`
- `compact-connect/` — copies from `backend/compact-connect`

Uncopied shared modules stay at this root, including `common_lambdas/__init__.py` and `common_lambdas/schema/license.py`.

`bin/assemble_runtime.py` merges those trees into the gitignored `.assembled/` directory. Copy-sync tests and `test_no_duplicate_shared_files.py` still read that assembled tree.

## Package build

`bin/build_and_install.sh` assembles `.assembled/`, builds the `common-lambdas` `0.1.0` wheel and sdist into gitignored `dist/`, and installs that wheel. The wheel and sdist contain the assembled runtime layout only:

- import packages `common_lambdas`, `common_test`, and `common_smoke_test`
- `common_lambdas_paths`, which returns installed `lambdas/` and fixture paths
- `lambdas/` package data, including `lambdas/common/tests/resources/`

Origin directories stay git source layout. They are not import roots. The build backend assembles before packaging, so `python -m build` and a later sdist produce the same installed files as the local wheel.

PsyPact pins `common-lambdas==0.1.0` and installs that wheel with the other Python dependencies. Until the package is public, install commands pass `--find-links` to `dist/`. Wrappers call `bind_psypact_schemas_and_config()` before importing a shared handler. CDK copies `lambdas/` from the installed package into each Lambda zip, then overlays the PSYPACT directory. The common layer pip-installs `lambdas/python/common/requirements.txt`. While the wheel is local, synth copies it into that layer entry and requirements use `--find-links .`.

Copied-file drift vs Cosmetology/JCC sources is checked by the tests in `copy_sync_tests/` (see that directory's README). Treat those copies like a semantically versioned package: do not change a file unless the change is backwards compatible with existing usages. Each backend project's `bin/run_tests.sh` and CodePipeline synth run the copy-sync suite.
