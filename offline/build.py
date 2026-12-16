#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 NomDeTom
"""Build the draw.io offline copy from an upstream jgraph/drawio checkout.

    offline/build.py TREE

TREE is a checkout with src/main/webapp and LICENSE (a sparse clone of the upstream tag is
enough). It is replaced by the built static web app. Only this much is kept:

  * the built web app in src/main/webapp is kept: the page, its scripts, styles, images, shapes,
    stencils, resources, maths and mxGraph's stylesheet. Everything the repository needs to
    build or host it -- source, servlets, cloud clients, the PWA worker, the viewer and the
    templates -- goes. Served as a static folder, nothing else may remain;
  * index.html gets a stricter Content-Security-Policy (no outside requests), no web-app
    manifest or canonical app.diagrams.net link, and a note saying what changed;
  * PreConfig.js starts in device mode, with no custom (web) fonts, no update check and no
    exit button, so the file menus stay local. The other integrations are still in the
    app, but their requests are blocked by the policy;
  * LICENSE comes along, because the copy is modified (Apache License 2.0).

Anything the app now needs that a new upstream tag no longer has stops this script with an
error, rather than publishing a page that half works. Running it twice changes nothing.
Stdlib only.
"""

import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

MARK = "drawio-offline"
ORIGIN = "https://github.com/jgraph/drawio"

# The built app's own files, relative to src/main/webapp. Keep this list small and test it in a
# browser: app.min.js loads the three minified bundles and mxgraph/css/common.css itself.
FILES = (
    "index.html",
    "js/bootstrap.js",
    "js/main.js",
    "js/app.min.js",
    "js/PreConfig.js",
    "js/PostConfig.js",
    "js/shapes-14-6-5.min.js",
    "js/stencils.min.js",
    "js/extensions.min.js",
    "js/math-print.js",
    "js/diagramly/Extensions.js",
    "styles/grapheditor.css",
    "styles/high-contrast.css",
)
DIRS = ("images", "resources", "shapes", "stencils", "math4", "mxgraph")

NOTE = """<!-- {mark}: draw.io by JGraph ({origin}), modified and stripped for offline use.
     Everything outside the built web app in src/main/webapp was removed, the Content-Security-Policy
     below was added, and js/PreConfig.js starts in device mode with cloud integrations, web fonts
     and the update check switched off. Apache License 2.0: see LICENSE. -->
"""

POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="'
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "media-src 'self' data: blob:; "
    "frame-src 'self' blob:; "
    "worker-src 'self' blob:; "
    "connect-src 'self' data: blob:\">"
)

CONFIG = """// Offline build: the page is the only origin. No cloud picker, web fonts or update check.
Object.assign(urlParams, { gapi: "0", od: "0", gh: "0", gl: "0", tr: "0", ms365: "0", picker: "0" });
window.DRAWIO_CONFIG = Object.assign({}, window.DRAWIO_CONFIG, {
	defaultMode: "device",
	enableCustomFonts: false,
	disableUpdate: true,
	noExitBtn: true
});
"""

CANONICAL = re.compile(r'^\s*<link rel="canonical"[^>]*>\s*$\n?', re.M)
MANIFEST = re.compile(r'^\s*<link rel="manifest"[^>]*>\s*$\n?', re.M)
EXTERNAL_META = re.compile(r'^\s*<meta[^>]+content="https?://[^"]+"[^>]*>\s*$\n?', re.M)


class BuildError(Exception):
    pass


def adapt_page(text):
    if MARK in text:
        return text
    first, sep, rest = text.partition("\n")
    if first.strip().lower() != "<!doctype html>":
        raise BuildError("index.html does not start with <!DOCTYPE html>")
    if "<meta charset=" not in rest:
        raise BuildError("index.html has no <meta charset=> to put the policy after")
    rest = CANONICAL.sub("", rest)
    rest = MANIFEST.sub("", rest)
    rest = EXTERNAL_META.sub("", rest)
    rest = rest.replace("<meta charset=", POLICY + "\n    <meta charset=", 1)
    return first + sep + NOTE.format(mark=MARK, origin=ORIGIN) + rest


def build(tree):
    tree = Path(tree)
    if (tree / "index.html").is_file() and MARK in (tree / "index.html").read_text(encoding="utf-8"):
        return  # already built
    web = tree / "src" / "main" / "webapp"
    if not web.is_dir():
        raise BuildError("no src/main/webapp: is this jgraph/drawio?")
    missing = [name for name in FILES if not (web / name).is_file()]
    missing += [name for name in DIRS if not (web / name).is_dir()]
    if missing:
        raise BuildError("the built app has changed: missing " + ", ".join(missing))
    pre = web / "js" / "PreConfig.js"
    if "window.DRAWIO_CONFIG = null;" not in pre.read_text(encoding="utf-8"):
        raise BuildError("js/PreConfig.js has changed: no 'window.DRAWIO_CONFIG = null;'")
    license_file = tree / "LICENSE"
    if not license_file.is_file():
        raise BuildError("no LICENSE: is this jgraph/drawio?")

    staging = Path(tempfile.mkdtemp(prefix=".drawio-offline-", dir=tree.parent))
    try:
        for name in FILES:
            dst = staging / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(web / name, dst)
        for name in DIRS:
            shutil.copytree(web / name, staging / name)
        shutil.copy2(license_file, staging / "LICENSE")

        page = staging / "index.html"
        text = adapt_page(page.read_text(encoding="utf-8"))
        page.write_text(text, encoding="utf-8")

        pre = staging / "js" / "PreConfig.js"
        pre.write_text(
            pre.read_text(encoding="utf-8").replace("window.DRAWIO_CONFIG = null;", CONFIG, 1),
            encoding="utf-8",
        )

        for path in tree.iterdir():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        for path in staging.iterdir():
            os.replace(path, tree / path.name)
        staging.rmdir()
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def main(argv):
    if len(argv) != 1:
        print("usage: offline/build.py TREE", file=sys.stderr)
        return 2
    try:
        build(argv[0])
    except (BuildError, OSError) as exc:
        print(f"offline/build: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
