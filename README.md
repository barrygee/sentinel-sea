# Sentinel Sea

See the ships around you on a live map, off grid. Sentinel Sea listens to the AIS signals ships send, using your own radio, and shows where each one is, where it is going and how fast. The map also has ferry routes, and ports with their VHF channels.

It reads no ship feeds from the internet, which it uses only when you ask it to download map areas. It needs an RTL-SDR dongle, and an aerial that hears marine VHF (162 MHz).

Sentinel Sea is one section of [Sentinel](https://github.com/barrygee/Sentinel) as an app of its own, built on [sentinel-platform](https://github.com/barrygee/sentinel-platform).

## Install

You need Git, and one of:

- **Linux:** Debian, Ubuntu or Raspberry Pi OS 64-bit, on x86_64 or arm64.
- **Mac:** Apple Silicon, with [Homebrew](https://brew.sh).

Run these as yourself, not with `sudo`. `install.sh` asks for your password when a step needs it:

```bash
sudo mkdir -p /opt/sentinel-sea && sudo chown "$USER" /opt/sentinel-sea
git clone https://github.com/barrygee/sentinel-sea.git /opt/sentinel-sea
cd /opt/sentinel-sea
./install.sh
```

Open **http://localhost:8130**. From another device, use this computer's address instead, such as `http://192.168.1.20:8130`.

The first install takes longest, as it builds the AIS decoder (Direwolf) and the dongle driver. Both stay in this folder. Sentinel Sea then starts by itself when the computer starts (Linux) or when you log in (Mac). `./install.sh --help` lists the options, and [Installing Sentinel](https://github.com/barrygee/sentinel-platform/blob/main/docs/native-install.md) explains them.

## First settings

Open **Settings**, the gear at the bottom right:

1. **App Settings › NAME & LOCATION:** set your latitude and longitude, then **APPLY CHANGES**.
2. **App Settings › MAP › Offline Maps:** draw an area, or press **WHOLE WORLD**.
3. **SDR › DEVICES:** set up your dongle and press **ADD** beside it ([below](#your-dongle)).
4. **SEA › DATA SOURCES › AIS SDR:** choose the dongle, then **APPLY CHANGES**.

The [Getting started guide](docs/getting-started.md) goes through this step by step, up to your first ships. It is also inside the app, at `/getting-started/`.

## Your dongle

SDR Manager looks after the dongles. **One runs on each computer**, on port 8000, started by the first Sentinel app installed that uses a radio.

- **Sentinel Sea runs it:** the dongle is under **SDR › DEVICES › This machine**. Set a password under **App Settings › ACCESS › SDR Manager Password**, name the dongle with its pencil, then press **ADD** beside it.
- **Another Sentinel app already runs it:** set the dongle up there. In Sentinel Sea, press **+ ADD A NEW SENTINEL HOST** and give `127.0.0.1`, port 8000 and that app's SDR Manager password. Then compare the certificate fingerprint with the one in that app, under **App Settings › ACCESS › Secure Connection**, and press **TRUST AND ADD**. Last, press **ADD** beside the dongle. If you later uninstall that app, run `./install.sh` here again, and Sentinel Sea takes the dongles over.
- **The dongle is on another computer:** add that computer the same way, by its address.

**A dongle serves one app at a time.** Sentinel Sea keeps its dongle at 162 MHz all the time, even with no page open, so the map is ready when you come back. To get the dongle back, set **AIS SDR** to **Not set**. To use ships and another radio feature together, use two dongles.

## Everyday use

On Linux, put `sudo` before the commands marked *. On a Mac, none need it.

| To | Run |
|---|---|
| Start, stop or restart * | `sentinel-sea start`, `sentinel-sea stop`, `sentinel-sea restart` |
| See whether it is running | `sentinel-sea status` |
| Find out what is wrong | `sentinel-sea doctor` |
| Read the log | `sentinel-sea logs` |
| Start the AIS decoder, if the map says it isn't running * | `sentinel-sea decoders enable ais` |
| Change a setting in `sentinel.env` * | `sentinel-sea config edit`, then `sentinel-sea restart` |
| Update | `sentinel-sea update` |

An update keeps your data. Reload the page in your browser afterwards.

**Backup:** your data is in `data/` and `sentinel.env`, in the install folder. Stop the app before you copy them.

**HTTPS:** the page is also on `https://localhost:8132`. Each device must trust its certificate once: follow [HTTPS](https://github.com/barrygee/sentinel-platform/blob/main/docs/https.md), using port 8132 where it says 8444, 8130 where it says 8080, and `sentinel-sea` for `sentinel`.

**Beside other Sentinel apps:** Sentinel Sea has its own command, services, data and ports (8130 to 8139), so it can run on the same computer as Sentinel or its other apps.

## Uninstall

This deletes your data and settings too. Add `--keep-data` to keep them.

```bash
sentinel-sea uninstall             # on Linux: sudo sentinel-sea uninstall
sudo rm /usr/local/bin/sentinel-sea
```

Then delete `/opt/sentinel-sea`, unless you kept your data, which is in it. On Linux the `sentinel` account stays, as other Sentinel apps may use it.

## Development

You need [uv](https://docs.astral.sh/uv/) and Node 24 or 25. Work in a separate clone from the installed one. If the app is installed on the same computer, stop it first, as both use port 8130.

```bash
git clone --recurse-submodules https://github.com/barrygee/sentinel-sea.git
cd sentinel-sea
uv sync
npm ci
```

| Task | Command |
|---|---|
| Run it | `uv run sentinel dev`, then open http://127.0.0.1:8130 |
| Hot reload for the web app | `npm run dev` as well, then open http://localhost:5173 |
| Build the web app | `npm run build`, then commit `spa-dist/` |
| Backend tests and checks | `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run lint-imports --config pyproject.toml` |
| Web tests and checks | `npm run lint`, `npm run typecheck`, `npm run test:coverage` |
| Browser and accessibility tests | `npx playwright install chromium` once, then `npm run test:e2e`, which tests the last build |

- **Deployment build:** none beyond `npm run build`. `./install.sh` serves the committed `spa-dist/`, so installing needs no Node.
- **Database:** SQLite. The app creates and updates its tables when it starts, so there is no migration step.
- **Docker:** not used. The app runs directly on the machine, under systemd or launchd.

The Sea section is in `section/`. The shared platform is the `sentinel/` submodule: change it in [its own repo](https://github.com/barrygee/sentinel-platform). [CLAUDE.md](CLAUDE.md) has the project's rules and how to move to a newer platform.

## Licence and disclaimer

Open source under the [Apache License 2.0](LICENSE). Copyright 2026 Barry Gee and the Sentinel contributors. Keep the [NOTICE](NOTICE) file with any copy you share; it also lists the third-party software and data.

Provided "as is", without warranty of any kind. Positions may be delayed, inaccurate or incomplete: **do not use Sentinel Sea for navigation, collision avoidance or any safety-of-life purpose.**
