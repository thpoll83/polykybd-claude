#!/usr/bin/env python3
"""Which keycap characters does a firmware draw that the font packs of a host release lack?

    <host>/.venv/bin/python pack_gaps.py --qmk <firmware checkout> --host-ref v1.43.17

The firmware image holds only the resident fonts. The other fonts are in the font packs of the
host, which flashes them when the keyboard connects. A keyboard with a new firmware and the packs
of an older host draws `!` for every character that is new in the packs.

It also compares the number of pack fonts with the number the firmware has room for
(FONTPACK_MAX_FONTS). Above it the firmware refuses a pack after its slot has been erased.

--qmk is a checkout (or worktree) AT the firmware version, --host-ref any tag or branch of the
host checkout. Exit code: 0 = every character has a font and every font has room, 1 = not, 2 =
cannot tell.
"""
import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
PACKS = "polyhost/res/fontpack"


def stop(why):
    print(f"pack_gaps: {why}", file=sys.stderr)
    sys.exit(2)


def git(repo, *args):
    # Audit: git with a list and without a shell. The path and the tag come from the command line
    # of the person who runs this script, the file names from "git ls-tree".
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if done.returncode:
        stop(f"git {' '.join(args)}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def strings(value):
    """Every string in the manifest: the names of the fonts that are in a pack are among them."""
    if isinstance(value, dict):
        return set().union(*map(strings, value.values())) if value else set()
    if isinstance(value, list):
        return set().union(*map(strings, value)) if value else set()
    return {value} if isinstance(value, str) else set()


def font_room(kb):
    """(fonts the firmware has room for, whether the resident fonts take places of them)."""
    text = (kb / "base" / "fontpack.h").read_text(encoding="utf-8")
    found = dict(re.findall(r"^#define\s+(FONTPACK_MAX_\w+)\s+(\d+)", text, re.M))
    if "FONTPACK_MAX_FONTS" not in found:
        stop("no FONTPACK_MAX_FONTS in base/fontpack.h")
    # Before FONTPACK_MAX_RESIDENT existed (up to firmware 1.28), one limit covered both.
    return int(found["FONTPACK_MAX_FONTS"]), "FONTPACK_MAX_RESIDENT" not in found


def main():
    root = HERE.parents[4]
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--qmk", type=Path, default=root / "qmk_firmware")
    ap.add_argument("--host", type=Path, default=root / "PolyKybdHost")
    ap.add_argument("--host-ref", required=True, help="tag of the published host release")
    args = ap.parse_args()
    kb = args.qmk / "keyboards" / "polykybd"
    sys.path[:0] = [str(args.host), str(kb / "dev" / "tools")]
    import check_glyph_coverage as coverage
    from polyhost.services.fontpack_reader import decode_pack

    names = git(args.host, "ls-tree", "--name-only", args.host_ref, PACKS + "/").decode().split()
    packs = [n for n in names if n.endswith(".plyf")]
    if not packs:
        stop(f"no font pack in {PACKS} at {args.host_ref}")
    fonts = []
    for name in packs:
        fonts += decode_pack(git(args.host, "show", f"{args.host_ref}:{name}"), Path(name).stem).fonts

    manifest = json.loads((kb / "fonts/generated/fontpack_bundles.manifest.json").read_text(encoding="utf-8"))
    packed = strings(manifest)
    table = coverage.load_font_table(str(kb))
    resident = [font for font in table if font[0] not in packed]
    if not resident or len(resident) == len(table):
        stop(f"cannot tell the resident fonts from the packed ones ({len(resident)} of {len(table)})")
    print(f"{len(resident)} resident fonts, {len(fonts)} fonts in {len(packs)} packs of {args.host_ref}")
    room, shared = font_room(kb)
    needed = len(fonts) + (len(resident) if shared else 0)
    crowded = needed > room
    print(f"{needed} of {room} font places used" + (": TOO MANY, the firmware refuses a pack" if crowded else ""))

    # The same table form as the resident fonts, so that font_for() skips the empty records of a pack too.
    table = resident + [(f.name, f.first, f.last, [(g["width"], g["height"], g["xAdvance"]) for g in f.glyphs])
                        for f in fonts]
    coverage.load_font_table = lambda _kb: table
    gaps, langs = coverage.find_gaps(str(kb))
    by_lang = collections.defaultdict(set)
    for cp, lang, key, col in gaps:
        by_lang[lang].add((cp, key, col))
    for lang, found in sorted(by_lang.items()):
        chars = " ".join(f"U+{cp:04X}" for cp in sorted({cp for cp, _, _ in found}))
        print(f"  {lang}: {len(found)} legends, {chars[:150]}")
    print(f"{len(gaps)} legends in {len(by_lang)} of {len(langs)} languages have no font")
    return 1 if gaps or crowded else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:                       # exit 1 means "fonts are missing", never "it stopped"
        stop(f"{type(e).__name__}: {e}")
