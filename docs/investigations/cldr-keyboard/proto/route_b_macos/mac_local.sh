#!/bin/bash
# Test on your own Mac: adds one keyboard layout, waits for your click in System
# Settings, checks what it types, and removes it again. No sudo, no settings file edited.
# Needs Apple's command line tools (xcode-select --install).
cd "$(dirname "$0")" || exit 1
command -v swiftc >/dev/null || { echo "swiftc is missing: run xcode-select --install"; exit 1; }
ID=org.polykybd.keyboardlayout.test.keylayout.PolyKybdslot1
D="$HOME/Library/Keyboard Layouts"; B="$D/PolyKybd.bundle"
[ -e "$B" ] && { echo "$B exists already, stopping"; exit 1; }
T=$(mktemp -d); LOG="$HOME/polykybd-layout-test.txt"; : > "$LOG"
say() { echo "$@" | tee -a "$LOG"; }
run() { say "## $1"; shift; "$@" 2>&1 | grep -v "duplicate\|been replaced" | tee -a "$LOG"; }
say "$(sw_vers | tr '\n' ' ') $(uname -m)"
echo "Building..."
swiftc -O -o "$T/tis" tis.swift || exit 1
BEFORE=$("$T/tis" current | cut -d' ' -f1)

cleanup() {
    trap - EXIT
    "$T/tis" select "$BEFORE" >/dev/null 2>&1
    run "disable" "$T/tis" disable $ID
    rm -rf "$B" "$T"
    echo "Removed. If 'PolyKybd slot 1' is still in System Settings, remove it there with '-'."
    echo "Please send this file: $LOG"
}
trap cleanup EXIT
trap 'exit 1' INT TERM

mkdir -p "$D"
python3 -B mkbundle.py "$B" v1 || exit 1
run "register" "$T/tis" register "$B"
run "enable" "$T/tis" enable $ID
echo
echo "macOS should have opened System Settings > Keyboard."
echo "Add the layout 'PolyKybd slot 1' (Input Sources > Edit > + > English, or Others)."
read -r -p "What did you see, and where was it? Type a short note, then Enter: " NOTE
say "note: $NOTE"
run "after your click" "$T/tis" find polykybd
echo "A test window opens now for some seconds. Do not type."
run "typed" "$T/tis" type $ID
python3 -B mkbundle.py "$B" v2
run "update: register" "$T/tis" register "$B"
run "update: still enabled?" "$T/tis" find polykybd
run "update: typed (ok=false is right here, the first letter must be ezh, U+0292)" "$T/tis" type $ID
