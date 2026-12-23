#!/usr/bin/env bash
# Check every file PolyKybd keeps byte-identical across repos.
# Exits non-zero if a copy drifted, or is missing in a repo that is checked out.
# A repo that is not checked out is reported as SKIP and does not fail the run.
set -uo pipefail

ROOT="${POLYKYBD_ROOT:-/home/user}"
QMK="$ROOT/qmk_firmware"
HOST="$ROOT/PolyKybdHost"
CTND="$ROOT/polykybd-ctnd"
WINC="$ROOT/wincompose"
fail=0
skipped=0

check() {  # check <label> <repo a> <path in a> <repo b> <path in b>
    local label=$1 a="$2/$3" b="$4/$5" repo
    for repo in "$2" "$4"; do
        if [ ! -d "$repo" ]; then
            echo "SKIP    $label"
            echo "         repo not checked out: $repo"
            skipped=1
            return
        fi
    done
    if [ ! -f "$a" ] || [ ! -f "$b" ]; then
        echo "MISSING $label"
        [ -f "$a" ] || echo "         absent: $a"
        [ -f "$b" ] || echo "         absent: $b"
        fail=1
    elif cmp -s "$a" "$b"; then
        echo "ok      $label"
    else
        echo "DRIFTED $label"
        echo "         $a"
        echo "         $b"
        fail=1
    fi
}

echo "--- frozen ISO index table (3 copies) ---"
check "iso_lang_country.py  qmk vs host" \
      "$QMK" keyboards/polykybd/lang/iso_lang_country.py \
      "$HOST" polyhost/services/iso_lang_country.py
check "iso_lang_country.py  qmk vs ctnd" \
      "$QMK" keyboards/polykybd/lang/iso_lang_country.py \
      "$CTND" station/iso_lang_country.py

echo "--- font manifests (qmk -> host) ---"
check "noto-fonts.yaml" \
      "$QMK" keyboards/polykybd/fonts/noto-fonts.yaml \
      "$HOST" polyhost/res/fonts/noto-fonts.yaml
check "fontpack_render_settings.json" \
      "$QMK" keyboards/polykybd/fonts/generated/fontpack_render_settings.json \
      "$HOST" polyhost/res/fontpack/fontpack_render_settings.json
check "lang_flags.json" \
      "$QMK" keyboards/polykybd/fonts/generated/lang_flags.json \
      "$HOST" polyhost/res/fontpack/lang_flags.json
check "regional_flags.py (flag designs)" \
      "$QMK" keyboards/polykybd/fonts/regional_flags.py \
      "$HOST" polyhost/services/regional_flag_designs.py
check "lang_sets.json" \
      "$QMK" keyboards/polykybd/lang/lang_sets.json \
      "$HOST" polyhost/res/lang_sets.json
check "os_layouts.yaml" \
      "$QMK" keyboards/polykybd/lang/os_layouts.yaml \
      "$HOST" tests/input/data/os_layouts.yaml

echo "--- QMK keycode table (qmk -> host layout editor) ---"
check "keycodes.h" \
      "$QMK" quantum/keycodes.h \
      "$HOST" polyhost/res/keycodes.h

echo "--- release script (qmk = host = wincompose) ---"
check "publish_release.py  qmk vs host" \
      "$QMK" scripts/publish_release.py "$HOST" scripts/publish_release.py
check "publish_release.py  qmk vs wincompose" \
      "$QMK" scripts/publish_release.py "$WINC" scripts/publish_release.py

echo "--- publish workflow (qmk = host) ---"
check "publish-release.yml  qmk vs host" \
      "$QMK" .github/workflows/publish-release.yml \
      "$HOST" .github/workflows/publish-release.yml

echo "--- J-Bot workflow (every checked-out repo that has it) ---"
JBOT=.github/workflows/jbot-review.yml
jbot_ref=""
jbot_count=0
for r in "$ROOT"/*/; do
    r=${r%/}
    if [ ! -f "$r/$JBOT" ]; then
        # Every PolyKybd repo has the workflow. A git checkout without it is a
        # gap; a directory that is no checkout is not a repo.
        if [ -e "$r/.git" ]; then
            echo "MISSING jbot-review.yml  ${r##*/}"
            echo "         absent: $r/$JBOT"
            fail=1
        fi
        continue
    fi
    jbot_count=$((jbot_count + 1))
    if [ -z "$jbot_ref" ]; then
        jbot_ref=$r
    else
        check "jbot-review.yml  ${jbot_ref##*/} vs ${r##*/}" "$jbot_ref" "$JBOT" "$r" "$JBOT"
    fi
done
echo "        jbot-review.yml found in $jbot_count checked-out repo(s); a repo that is not checked out is not compared"
if [ "$jbot_count" -lt 2 ]; then
    echo "SKIP    jbot-review.yml"
    echo "         $jbot_count checked-out repo(s) under $ROOT have $JBOT; 2 are needed to compare"
    skipped=1
fi

echo "--- shared skills live ONLY in polykybd-claude ---"
SHARED="$ROOT/polykybd-claude/.claude/skills"
if [ ! -d "$SHARED" ]; then
    echo "MISSING polykybd-claude is not attached: $SHARED"; fail=1
else
    for s in $(ls "$SHARED"); do
        for r in "$ROOT"/*/; do
            [ "$r" = "$ROOT/polykybd-claude/" ] && continue
            if [ -e "$r.claude/skills/$s" ]; then
                echo "STALE   skill $s also in ${r%/} (delete that copy)"; fail=1
            fi
        done
    done
    echo "ok      shared skills checked against every repo under $ROOT"
fi

echo
if [ "$fail" = 0 ] && [ "$skipped" = 0 ]; then
    echo "all mirrors in sync"
elif [ "$fail" = 0 ]; then
    echo "all compared mirrors in sync; the SKIP lines above were not compared"
else
    echo "DRIFT FOUND — see SKILL.md section 3 before copying either way"
fi
echo "NOTE: this covers COPIES only. Generated artifacts need their generator re-run"
echo "      (SKILL.md section 2) — no cmp can detect a generator whose input path died."
exit $fail
