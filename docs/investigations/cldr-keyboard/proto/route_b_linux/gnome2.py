import subprocess,os,time,sys
from gi.repository import Gio,GLib
T=os.environ['HOME']; out=T+'/out.txt'
bus=Gio.bus_get_sync(Gio.BusType.SESSION)
def call(n,p,i,m,a=None): return bus.call_sync(n,p,i,m,a,None,0,8000,None)
def ev(js):
    try: return call('org.gnome.Shell','/org/gnome/Shell','org.gnome.Shell','Eval',GLib.Variant('(s)',(js,))).unpack()
    except Exception as e: return str(e)[:200]
for _ in range(24):
    if ev('1')==(True,'1'): break
    time.sleep(.5)
v=ev("1"); print("shell",v)
if not (isinstance(v,tuple) and v[0]): sys.exit("shell not up")
S=Gio.Settings.new('org.gnome.desktop.input-sources')
env=dict(os.environ,WAYLAND_DISPLAY='wayland-test',GDK_BACKEND='wayland',GTK_IM_MODULE=os.environ.get('IMM','simple')); env.pop('DISPLAY',None)
def sess():
    p=call('org.gnome.Mutter.RemoteDesktop','/org/gnome/Mutter/RemoteDesktop','org.gnome.Mutter.RemoteDesktop','CreateSession').unpack()[0]
    call('org.gnome.Mutter.RemoteDesktop',p,'org.gnome.Mutter.RemoteDesktop.Session','Start'); return p
p=sess()
def key(k,d): call('org.gnome.Mutter.RemoteDesktop',p,'org.gnome.Mutter.RemoteDesktop.Session','NotifyKeyboardKeycode',GLib.Variant('(ub)',(k,d)))
def tap(k,mods=()):
    for m in mods: key(m,True)
    key(k,True); key(k,False)
    for m in reversed(mods): key(m,False)
    time.sleep(.03)
def run(src):
    S.set_value('sources',GLib.Variant('a(ss)',[('xkb',src)])); Gio.Settings.sync(); time.sleep(1)
    c=subprocess.Popen(['/usr/bin/python3.12',T+'/entry.py',out],env=env,stderr=subprocess.DEVNULL)
    try:
        time.sleep(3); ev('Main.overview.hide()'); time.sleep(1)
        SH,AG=42,100
        for k,m in [(16,()),(16,(SH,)),(16,(AG,)),(16,(AG,SH)),(17,()),(40,()),(18,()),(30,()),(31,())]: tap(k,m)
        tap(58); tap(16); tap(17); tap(58)
        time.sleep(.5); r=open(out).read()
    finally: c.kill(); c.wait()
    print(src,'active|text =',r,[f'{ord(x):04X}' for x in r.split('|',1)[1]])

f=T+'/.config/xkb/symbols/polykybd'; orig=open(f).read()
run('polykybd')
open(f,'w').write(orig.replace('U0167, U0166','U0111, U0110'))
try:
    print('file changed; same source set again:'); run('polykybd')
    S.set_value('sources',GLib.Variant('a(ss)',[('xkb','us')])); Gio.Settings.sync(); time.sleep(1)
    print('after switching to us and back:'); run('polykybd')
finally: open(f,'w').write(orig)
