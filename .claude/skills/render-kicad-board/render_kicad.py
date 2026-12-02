#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Render a KiCad board for review: layer pictures (SVG -> PNG) and 3D views.

    python3 render_kicad.py layers BOARD.kicad_pcb OUT.png [--layers F.Cu,F.SilkS,Edge.Cuts]
                                    [--width 1730] [--crop X0,Y0,X1,Y1]
    python3 render_kicad.py 3d BOARD.kicad_pcb OUTDIR [--models DIR] [--subst OLD=NEW[@SX,SY]]...
                                    [--views top,front,side,back,bottom] [--size 1800x1900]

layers: kicad-cli exports the layers as one SVG of the board area, headless Chromium
(Playwright, preinstalled) turns it into a PNG. --crop cuts out a part, as fractions
of the picture (0..1), for example 0.5,0.6,1,1 for the bottom-right quarter.

3d: renders a copy of the board with every DNP part fitted (hand-soldered
connectors show), each --subst applied to the model file names in the file text
(pcbnew drops Models() edits on save), missing .wrl models downloaded from
kicad-packages3D 9.0.0 into --models, and the views rendered in parallel with
kicad-cli pcb render. Example --subst for the rig board:
    SOP-16_4.55x10.3mm_P1.27mm.wrl=SOP-16_4.4x10.4mm_P1.27mm.wrl
    DHVQFN-16-1EP_2.5x3.5mm_P0.5mm_EP1x2mm.wrl=QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm.wrl@0.833,1.167
(the second one also scales the stand-in model to the real body)."""
import argparse
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request

VIEWS = {
    "top": ["--side", "top"],
    "front": ["--side", "top", "--perspective", "--rotate", "-40,0,25", "--zoom", "0.9"],
    "back": ["--side", "top", "--perspective", "--rotate", "40,0,-150", "--zoom", "0.9"],
    "side": ["--side", "top", "--perspective", "--rotate", "-55,0,-70", "--zoom", "0.9"],
    "bottom": ["--side", "bottom"],
}
MODELS_URL = "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/9.0.0/"


def layers(args):
    with tempfile.TemporaryDirectory() as d:
        svg = os.path.join(d, "board.svg")
        r = subprocess.run(["kicad-cli", "pcb", "export", "svg", "--layers", args.layers,
                            "--mode-single", "--exclude-drawing-sheet", "--page-size-mode", "2",
                            "-o", svg, args.board], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(r.stdout + r.stderr)
        html = os.path.join(d, "board.html")
        open(html, "w").write("<html><body style='margin:0;background:#fff'>"
                              f"<img src='board.svg' style='width:{args.width}px'></body></html>")
        png = os.path.join(d, "board.png")
        js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
              f"const p=await b.newPage({{viewport:{{width:{args.width},height:1000}}}});"
              f"await p.goto('file://{html}');await p.locator('img').screenshot({{path:'{png}'}});"
              "await b.close();})()")
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(r.stdout + r.stderr)
        if args.crop:
            from PIL import Image
            im = Image.open(png)
            x0, y0, x1, y1 = (float(v) for v in args.crop.split(","))
            w, h = im.size
            im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))).save(args.out)
        else:
            shutil.copy(png, args.out)
    print("wrote", args.out)


def valid_model(path):
    """A real VRML model, not an HTML error page saved under the model's name."""
    try:
        with open(path, "rb") as f:
            head = f.read(5)
        return head == b"#VRML" and os.path.getsize(path) >= 2600
    except OSError:
        return False


SAFE_LIB = re.compile(r"[A-Za-z0-9_.+-]+\.3dshapes")
SAFE_NAME = re.compile(r"[A-Za-z0-9_.,+()-]+\.wrl")


def fetch_model(models, lib, name):
    # The names come from the board file: allow only plain library and file names,
    # so a crafted model path cannot write outside the models folder.
    if not (SAFE_LIB.fullmatch(lib) and SAFE_NAME.fullmatch(name)) or ".." in lib + name:
        return f"skipped model {lib}/{name}: not a plain library/file name"
    dest = os.path.join(models, lib, name)
    if os.path.commonpath([os.path.realpath(dest), os.path.realpath(models)]) != os.path.realpath(models):
        return f"skipped model {lib}/{name}: outside {models}"
    if valid_model(dest):
        return None
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    try:
        data = urllib.request.urlopen(MODELS_URL + f"{lib}/{name}", timeout=60).read()
    except Exception as e:   # noqa: BLE001 - a missing model only leaves a gap in the render
        return f"no model {lib}/{name}: {e}"
    if len(data) < 2600 or not data.startswith(b"#VRML"):   # an error page, not a model
        return f"no model {lib}/{name} (got {len(data)} bytes)"
    tmp = f"{dest}.{os.getpid()}.{threading.get_ident()}.part"   # one per writer
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)   # a partial download never has the model's name
    return f"downloaded {lib}/{name}"


def fetch_models(text, models):
    """Download every model the board names that the models folder lacks, 8 at a time."""
    wanted = sorted(set(re.findall(r'\(model "\$\{KICAD\d_3DMODEL_DIR\}/([^/"]+)/([^"]+\.wrl)"', text)))
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for msg in pool.map(lambda m: fetch_model(models, *m), wanted):
            if msg:
                print(msg)


def render3d(args):
    bad = [v for v in args.views.split(",") if v not in VIEWS]
    if bad:
        sys.exit(f"unknown view(s) {','.join(bad)}; known: {','.join(VIEWS)}")
    import pcbnew
    os.makedirs(args.outdir, exist_ok=True)
    models = os.path.abspath(args.models)
    os.makedirs(models, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        copy = os.path.join(d, "render.kicad_pcb")
        pro = args.board[:-len("kicad_pcb")] + "kicad_pro"
        if os.path.exists(pro):
            shutil.copy(pro, copy[:-len("kicad_pcb")] + "kicad_pro")
        b = pcbnew.LoadBoard(args.board)
        for f in b.GetFootprints():
            if f.IsDNP():
                f.SetDNP(False)
        if not pcbnew.SaveBoard(copy, b):
            sys.exit("could not save the render copy")
        text = open(copy).read()
        # ${KIPRJMOD} would point at the temporary folder of the copy.
        text = text.replace("${KIPRJMOD}", os.path.dirname(args.board))
        for sub in args.subst:
            old, new = sub.split("=", 1)
            scale = None
            if "@" in new:
                new, sc = new.split("@", 1)
                scale = [float(v) for v in sc.split(",")]
            # Only the model blocks that named OLD get NEW and the scale; a footprint
            # that already used NEW keeps its own scale.
            pat = re.compile(r'(\(model "[^"]*)' + re.escape(old) + r'("(?:\s*\((?:opacity|hide)[^)]*\))*\s*\(offset\s*\(xyz [^)]*\)\s*\)'
                             r'\s*\(scale\s*)(\(xyz [^)]*\))')
            def swap(m, new=new, scale=scale):
                xyz = f"(xyz {scale[0]} {scale[1]} 1)" if scale else m.group(3)
                return m.group(1) + new + m.group(2) + xyz
            text, n = pat.subn(swap, text)
            print(f"substituted {old} -> {new} in {n} footprints")
        open(copy, "w").write(text)
        fetch_models(text, models)
        env = dict(os.environ, KICAD8_3DMODEL_DIR=models, KICAD9_3DMODEL_DIR=models)
        w, h = args.size.split("x")
        for f in os.listdir(args.outdir):   # views of an earlier run with other --views
            if re.fullmatch(r"\d+_(" + "|".join(VIEWS) + r")\.png", f):
                os.remove(os.path.join(args.outdir, f))
        procs = []
        failed = 0
        try:
            for i, v in enumerate(args.views.split(",")):
                out = os.path.join(args.outdir, f"{i + 1}_{v}.png")
                procs.append((out, subprocess.Popen(
                    ["kicad-cli", "pcb", "render", *VIEWS[v], "--quality", "high",
                     "--background", "opaque", "-w", w, "-h", h, "-o", out, copy],
                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)))
            for out, p in procs:
                _o, err = p.communicate(timeout=600)
                if p.returncode == 0:
                    print("wrote " + out)
                else:
                    failed += 1
                    print(f"failed {out}: {err[-500:]}")
                    if os.path.exists(out):
                        os.remove(out)
        finally:
            for _out, p in procs:   # a timeout or Ctrl-C leaves no render running
                if p.poll() is None:
                    p.kill()
                    p.wait()
        if failed:
            sys.exit(f"{failed} view(s) failed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("layers")
    a.add_argument("board")
    a.add_argument("out")
    a.add_argument("--layers", default="F.Cu,F.SilkS,F.Mask,Edge.Cuts")
    a.add_argument("--width", type=int, default=1730)
    a.add_argument("--crop")
    a.set_defaults(fn=layers)
    b = sub.add_parser("3d")
    b.add_argument("board")
    b.add_argument("outdir")
    b.add_argument("--models", default=os.path.join(tempfile.gettempdir(), "kicad-models3d"))
    b.add_argument("--subst", action="append", default=[])
    b.add_argument("--views", default="top,front,side,back,bottom")
    b.add_argument("--size", default="1800x1900")
    b.set_defaults(fn=render3d)
    args = ap.parse_args()
    args.board = os.path.abspath(args.board)
    args.fn(args)


if __name__ == "__main__":
    main()
