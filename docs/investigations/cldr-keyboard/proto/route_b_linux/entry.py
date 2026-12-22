import gi,os,sys; gi.require_version('Gtk','4.0')
from gi.repository import Gtk,GLib
out=sys.argv[1]
def act(app):
    w=Gtk.ApplicationWindow(application=app,title='t',default_width=600,default_height=200); e=Gtk.Text(); w.set_child(e); w.present(); e.grab_focus()
    def dump():
        # Replaced in one step: a reader never sees an empty file.
        with open(out+'.new','w') as f: f.write(f"{int(w.is_active())}|{e.get_text()}")
        os.replace(out+'.new',out); return True
    GLib.timeout_add(150,dump)
a=Gtk.Application(application_id='org.test.entry'); a.connect('activate',act); a.run([])
