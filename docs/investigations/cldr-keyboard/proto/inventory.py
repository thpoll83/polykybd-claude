"""Task 2: inventory of cldr/keyboards/3.0/*.xml -> data/inventory.csv."""
import csv
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cldrkb import KB_DIR, Keyboard  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'inventory.csv')
os.makedirs(os.path.dirname(OUT), exist_ok=True)

FIELDS = ['file', 'locale', 'name', 'conformsTo', 'draft', 'attribution', 'hw_form',
          'hw_layers', 'hw_layer_modifiers', 'touch_layer_sets', 'touch_layers', 'has_displays',
          'n_display', 'baseCharacter', 'n_keys_explicit', 'n_transforms_simple',
          'n_transforms_backspace', 'n_reorders', 'n_markers', 'markers', 'longpress_keys',
          'flick_keys', 'multitap_keys', 'import_warnings']

rows = []
for path in sorted(glob.glob(os.path.join(KB_DIR, '3.0', '*.xml'))):
    kb = Keyboard(path)
    form, hw = kb.hardware
    touch = [ls for ls in kb.layer_sets if ls[0] == 'touch']
    tr = kb.transforms
    mk = sorted(kb.markers())
    keys_el = kb.root.find('keys')
    rows.append({
        'file': os.path.basename(path), 'locale': kb.locale, 'name': kb.info.get('name'),
        'conformsTo': kb.conforms_to, 'draft': kb.draft or '',
        'attribution': kb.info.get('attribution', ''),
        'hw_form': form or '', 'hw_layers': len(hw),
        'hw_layer_modifiers': ' | '.join(l.modifiers or '' for l in hw),
        'touch_layer_sets': len(touch), 'touch_layers': sum(len(t[2]) for t in touch),
        'has_displays': kb.has_displays,
        'n_display': len(kb.display_by_output) + len(kb.display_by_keyid),
        'baseCharacter': '' if kb.base_character == '\u25cc' else f'U+{ord(kb.base_character[0]):04X}',
        'n_keys_explicit': len(keys_el.findall('.//key')) if keys_el is not None else 0,
        'n_transforms_simple': sum(1 for t in tr if t.kind == 'transform' and t.type == 'simple'),
        'n_transforms_backspace': sum(1 for t in tr if t.type == 'backspace'),
        'n_reorders': sum(1 for t in tr if t.kind == 'reorder'),
        'n_markers': len(mk), 'markers': ' '.join(mk),
        'longpress_keys': sum(1 for k in kb.keys.values() if k.long_press),
        'flick_keys': sum(1 for k in kb.keys.values() if k.flick),
        'multitap_keys': sum(1 for k in kb.keys.values() if k.multi_tap),
        'import_warnings': '; '.join(kb.log),
    })

with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, FIELDS)
    w.writeheader()
    w.writerows(rows)
for r in rows:
    print(f"{r['file']:28} {r['locale']:22} form={r['hw_form']:6} hwL={r['hw_layers']} "
          f"touchL={r['touch_layers']:2} disp={r['n_display']:3} tr={r['n_transforms_simple']:4} "
          f"bs={r['n_transforms_backspace']:2} reo={r['n_reorders']:2} mk={r['n_markers']:2} {r['import_warnings']}")
print('wrote', os.path.normpath(OUT))
