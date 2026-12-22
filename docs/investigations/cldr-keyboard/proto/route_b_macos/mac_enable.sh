#!/bin/bash
# Second macOS test: TISEnableInputSource answers 0, but the layout stays disabled. Why?
cd "$(dirname "$0")" || exit 1
sw_vers | tr '\n' ' '; uname -m
swiftc -O -o tis tis.swift || exit 1
ID=org.polykybd.keyboardlayout.test.keylayout.PolyKybdslot1
D="$HOME/Library/Keyboard Layouts"; B="$D/PolyKybd.bundle"
t() { echo "## $1"; shift; perl -e 'alarm 40; exec @ARGV' "$@" 2>&1 | grep -v '^$\|duplicate\|been replaced'; }
t "control: Apple German" ./tis enablewait com.apple.keylayout.German
t "ABC" ./tis select com.apple.keylayout.ABC
mkdir -p "$D"; python3 mkbundle.py "$B" v1
t "register" ./tis register "$B"
t "enable" ./tis enablewait $ID
t "settings entry" defaults write com.apple.HIToolbox AppleEnabledInputSources -array-add '<dict><key>InputSourceKind</key><string>Keyboard Layout</string><key>KeyboardLayout ID</key><integer>-28731</integer><key>KeyboardLayout Name</key><string>PolyKybd slot 1</string></dict>'
t "after the entry" ./tis find polykybd
t "select" ./tis select $ID
t "typed" ./tis type $ID tap
killall TextInputMenuAgent cfprefsd 2>&1
sleep 3
t "after the restart of the menu agent" ./tis find polykybd
t "select" ./tis select $ID
t "typed" ./tis type $ID tap
python3 mkbundle.py "$B" v2
t "update while in use: register" ./tis register "$B"
t "update: still enabled?" ./tis find polykybd
t "update: typed (Q must give U+0292)" ./tis type $ID tap
defaults delete com.apple.HIToolbox AppleEnabledInputSources
t "removed while enabled: current" ./tis current
rm -r "$B"
t "removed" ./tis find polykybd
sudo mkdir -p "/Library/Keyboard Layouts"; sudo python3 mkbundle.py "/Library/Keyboard Layouts/PolyKybd.bundle" v1
t "system folder: register" ./tis register "/Library/Keyboard Layouts/PolyKybd.bundle"
t "system folder: enable" ./tis enablewait $ID
t "system folder: typed" ./tis type $ID tap
