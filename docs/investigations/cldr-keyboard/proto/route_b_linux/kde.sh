K=$HOME; $K/kwin_wayland --virtual --socket wayland-kde --no-lockscreen >$K/kwin.log 2>&1 & sleep 3
L(){ dbus-send --session --print-reply --dest=org.kde.keyboard /Layouts org.kde.KeyboardLayouts.$1 $2 2>&1 | tr -s ' \n' ' ' | sed 's/.*serial=[0-9]* reply_serial=[0-9]*//' | cut -c1-400; }
echo "list:$(L getLayoutsList)"
export WAYLAND_DISPLAY=wayland-kde GDK_BACKEND=wayland GTK_IM_MODULE=simple; unset DISPLAY
one(){ /usr/bin/python3.12 $K/../entry.py $K/out.txt 2>/dev/null & p=$!; sleep 2; $K/inj 16 42+16 100+16 100+42+16 17 40 18 30 31 58 16 17 58; sleep .4; echo "$1 -> $(cat $K/out.txt)"; kill $p; }
for i in 1 2; do L setLayout uint32:$i >/dev/null; one "layout $i"; done
sed -i 's/U0167, U0166/U0111, U0110/' $K/.config/xkb/symbols/polykybd
L setLayout uint32:0 >/dev/null; L setLayout uint32:1 >/dev/null; one "file changed, switched away and back"
dbus-send --session --type=signal /Layouts org.kde.keyboard.reloadConfig; sleep .5; L setLayout uint32:1 >/dev/null; one "after reloadConfig signal"
kill %1
