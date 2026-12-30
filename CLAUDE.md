# CLAUDE.md

`sentinel-sea` is the standalone Sentinel Sea app: the Sea section (ships) on the shared platform,
`sentinel-platform`, mounted as a git submodule at `sentinel/` and pinned to a tag.

**Status: complete as an app of its own**: the backend, the web app and the native install. The other sections are still being split out of
Sentinel. The plan and the handoff are in the platform repo: `docs/split/PLAN.md` and `docs/split/HANDOFF.md`, newest on its `main`, not in the pinned submodule.

## Rules
- `~/code/Sentinel` is the original app and is **read-only**.
- Never edit files in `sentinel/`: change the platform in its own repo, tag it, then move the pin here.
- Sea imports the platform's `backend` and nothing else: no other section, hub, docs or composer. import-linter checks it.
  It starts and stops its decoder only through the bus (`services/sea_ais_receiver.py`), and tries the chosen SDR again every
  minute while it isn't decoding (`module.py`). `feed_status()` reports a chosen SDR that won't start as `receiver-down`.
- A new API route also needs a rule in the platform's `backend/security/guard-policy.json`, or the app won't start.
- Sea runs without the SDR section. It tunes a radio only for its AIS decoder. Hide anything else that tunes or records
  while `useListening().available` is false.
- `spa-dist/` is committed, because an install serves it: run `npm run build` and commit the result with every web change.
- Feature branches, Conventional Commits, PRs. No tests until the owner confirms at push time.

## Where things are
| Path | What |
|---|---|
| `section/backend/` | `sentinel_sea` and its tests |
| `section/frontend/` | `@sentinel/section-sea` |
| `e2e/` | Browser and accessibility specs, with a stubbed API (`support/seaApp.ts`, on the platform's stubs) |
| `spa-dist/` | The built web app |
| `package.json`, `package-lock.json` | The npm workspace: Sea's package and the platform's. Run `npm` from here |
| `sentinel-app.json` | The app's id, title, ports (8130 to 8139), components and decoders |
| `pyproject.toml`, `uv.lock` | One venv for the whole app, at the platform's tested versions |
| `conftest.py`, `app_tests/` | Loads the platform's test fixtures from the submodule; the tests of the app's own files |
| `install.sh` | A copy of the platform's `scripts/install/app-install.sh` |
| `docs/getting-started.md` | The guide the app shows at `/getting-started/`. Links must be full `https://` addresses |
| `README.md` | For users: install, first settings, the dongle, everyday commands. Update it when any of them change |

## Commands
```bash
git submodule update --init          # fetch the platform
uv sync                              # make .venv/
uv run sentinel dev                  # http://127.0.0.1:8130, data in .dev-data/
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run lint-imports --config pyproject.toml

npm ci                               # Node 24 or 25
npm run dev                          # hot reload on :5173; needs `sentinel dev` running
npm run build                        # writes spa-dist/
npm run lint && npm run typecheck
npm run test:coverage                # held at 100%
npm run test:e2e                     # tests spa-dist/, so build first
```

## AIS without a dongle
SDR Manager can pretend to have two dongles, so the app runs without touching real ones. Use a port other than 8000,
which an installed Sentinel's SDR Manager has, and an internal range other than 14000, where real dongles' `rtl_tcp` listens:

```bash
SDR_MANAGER_LOCAL_HARDWARE=fake SDR_MANAGER_LOCAL_INTERNAL_PORT_BASE=15000 SDR_MANAGER_LOCAL_HTTP_PORT=8139 uv run sentinel run sdr-manager-local
SDR_MANAGER_LOCAL_HTTP_PORT=8139 uv run sentinel run app
```

`sentinel dev --with-local-sdrs` runs both too, but doesn't forward `/api/sdr-manager/local/*`, so the dongles can't be set up in its Settings.

The decoder is a process of its own. It needs pyais, and Direwolf from the platform's build script:

```bash
uv sync --group decoders
sentinel/scripts/install/decoders/build-direwolf.sh
PATH="$PWD/sentinel/.native/bin:$PATH" uv run --group decoders sentinel run decoder ais
```

A pretend dongle can be added and chosen, but sends no signal. To see ships, serve `rtl_tcp` with AIS modulated on
161.975 and 162.025 MHz, and add its host and port as a radio. The request guard answers `curl` with 404 unless it sends
`Sec-Fetch-Site: same-origin`, as a browser does.

## Moving the platform pin
Check out the new tag in `sentinel/`, refresh `constraint-dependencies` in `pyproject.toml` (its comment gives the
command), match the `decoders` group to the platform's, and run `uv lock`. For npm, copy any change to the platform's `overrides` into `package.json` (npm reads them only
from the root) and run `npm install`. Then run `npm run build` and the checks above.

`npm install` on a Mac drops `@emnapi/core` and `@emnapi/runtime` from `package-lock.json`, which Linux needs. Copy both
entries back from `sentinel/package-lock.json`.
