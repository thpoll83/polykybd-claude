#!/bin/bash
# All macOS steps, for a throw-away machine. Never stops at a failed step.
cd "$(dirname "$0")" || exit 1
sw_vers | tr '\n' ' '; uname -m
swiftc -O -o tis tis.swift || exit 1
ID=org.polykybd.keyboardlayout.test.keylayout.PolyKybdslot1
D="$HOME/Library/Keyboard Layouts"; B="$D/PolyKybd.bundle"
t() { local n=$1; shift; echo "## $n"; perl -e 'alarm 60; exec @ARGV' "$@" 2>&1 | grep -v '^$'; }
mkdir -p "$D"
F=$(mktemp -d); python3 mkbundle.py "$F/x.keylayout"

(./tis watch polykybd 25 | sed 's/^/[running process] /') & W=$!
sleep 2
python3 mkbundle.py "$B" v1
t "1 copied only" ./tis find polykybd
sleep 5
t "1 copied, 5 s later" ./tis find polykybd
t "2 register" ./tis register "$B"
t "2 new process" ./tis find polykybd
t "3 select without enable" ./tis select $ID
t "3 enable" ./tis enable $ID
t "3 listed" ./tis find polykybd
t "3 select" ./tis select $ID
t "3 new process" ./tis current
t "4 layout data" ./tis translate $ID
t "4 typed, event to the window" ./tis type $ID
t "4 typed, event tap" ./tis type $ID tap
defaults read com.apple.HIToolbox AppleEnabledInputSources
wait $W

python3 mkbundle.py "$B" v2
t "5 changed file, new process" ./tis translate $ID
t "5 typed" ./tis type $ID
t "5 register again" ./tis register "$B"
t "5 after register" ./tis translate $ID
t "5 US" ./tis select com.apple.keylayout.ABC
t "5 back" ./tis select $ID
t "5 after switching" ./tis translate $ID
t "5 disable" ./tis disable $ID
t "5 enable" ./tis enable $ID
t "5 after disable and enable" ./tis translate $ID
rm -r "$B"; sleep 1; python3 mkbundle.py "$B" v2; t "5 register" ./tis register "$B"
t "5 after delete and new copy" ./tis translate $ID

t "6 US" ./tis select com.apple.keylayout.ABC
t "6 disable" ./tis disable $ID
rm -r "$B"
t "6 removed" ./tis find polykybd
sleep 5
t "6 removed, 5 s later" ./tis find polykybd

python3 mkbundle.py "$D/PolyKybdFlat.keylayout"
t "7 flat file" ./tis find polykybd
t "7 flat register" ./tis register "$D/PolyKybdFlat.keylayout"
t "7 flat new process" ./tis find polykybd
rm "$D/PolyKybdFlat.keylayout"
