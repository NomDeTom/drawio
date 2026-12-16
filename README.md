# draw.io — offline build

This fork of [JGraph's draw.io](https://github.com/jgraph/drawio) holds the build for a general offline copy of
the draw.io editor. The branch `offline` contains only this README, the build script (`offline/build.py`) and the
GitHub Actions workflow that builds from an upstream tag; the upstream repository is not modified or merged here.

## What the offline build is

`offline/build.py` takes a checkout of an upstream `v*` tag (only `src/main/webapp` and `LICENSE` are needed; the
workflow does a sparse, shallow clone) and keeps the built web app only:

- `index.html`, its scripts (`js/`), styles, images, resources, shapes, stencils, maths and mxGraph's stylesheet;
- everything else in the repository — source, servlets, cloud clients, the PWA worker, the viewer, templates —
  is removed;
- `index.html` gets a strict Content-Security-Policy that blocks every request outside the page's own origin, has
  no web-app manifest or canonical `app.diagrams.net` link, and carries a note saying the copy is modified;
- `js/PreConfig.js` starts in device mode, with custom (web) fonts, the update check and the exit button off, so
  the file menus stay local. The app still contains links to draw.io's help and other sites; they open a new page
  only when a visitor chooses them, and the policy blocks every automatic outside request;
- `LICENSE` is kept.

The result is a static folder with `index.html` at its root, ready to serve with no build step.

## Serving it

Serve the folder over HTTP with any static server, for example:

```sh
python3 -m http.server 8000
```

Then open `http://localhost:8000/`. Do not open `index.html` from `file://`: its policy and browser features need a
web origin. The editor draws and saves to the device; its settings and drafts stay in the browser.

## Licence and credit

draw.io is JGraph's editor, at <https://github.com/jgraph/drawio> and <https://www.drawio.com>. This offline copy is
modified from JGraph's source as described above and keeps the Apache License 2.0 in `LICENSE`. The build removes
the cloud and packaging parts and adds the Content-Security-Policy and configuration changes; the drawing editor
itself is unmodified.

## Releases and box bundle

One workflow, `.github/workflows/offline-release.yml`, builds two outputs from the same upstream tag:

1. **Public release**: a GitHub release tagged with the upstream tag (for example `v32.8.8`), with the asset
   `drawio-offline-v32.8.8.zip` (plain static files, `index.html` at the root; no irate-box marker) and release
   notes naming the upstream commit and the asset's SHA-256.
2. **Irate-box bundle**: a workflow artifact `irate-box-drawio-v32.8.8` holding the same static tree plus
   `irate-box-bundle.json` (`app: drawio`, repository, ref, upstream commit, built time, run id). Artifacts expire
   after 90 days, so the workflow also refreshes the bundle.

Triggers:

- **Weekly schedule** (`offline-release.yml` on the default branch): finds the newest upstream `v*` tag. If it is
  newer than the fork's newest release, it builds and publishes both outputs. If not, it rebuilds only the bundle
  artifact when the last successful run is more than 30 days old, with no new release.
- **Manual dispatch** (`tag` input, default the newest upstream `v*` tag): builds that upstream tag and publishes
  both outputs. To rebuild a tag that already has a release, give it a suffix (`v32.8.8-2`); the asset and artifact
  get the same suffix, while the upstream source tag stays `v32.8.8`. Dispatching the base tag again also picks the
  next free suffix.

The branch `offline` must be the fork's default branch for the weekly schedule to run.

## Following upstream

There is nothing to merge: when JGraph tags a new `v*`, the weekly run builds it (or dispatch the workflow with that
tag). The offline branch only holds `offline/build.py`, the workflow and this README; if a new upstream build moves
or removes a file that `offline/build.py` needs, the build fails and reports the missing file, and that list is
updated in the fork before rebuilding.
