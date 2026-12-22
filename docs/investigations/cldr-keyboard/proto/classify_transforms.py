"""Task 4b: classify every transform by the state a key-side engine needs to run it.

Classes (my own, not from the spec):
  deadkey   : marker followed by exactly one single-char atom, or marker+marker.
              Needs ONE pending-marker state and a lookup table. No knowledge of
              text already in the document.
  context   : matches >= 1 already-emitted character before the last key. Needs a
              history of emitted text, and must delete it (Backspace) to replace it.
  regex     : uses quantifiers, alternation, anchors or '.' over context.
  reorder   : <reorder> element. Needs context + normalization.
  backspace : transforms type="backspace".
Output: data/transforms_classified.csv and a summary per file.
"""
import collections
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cldrkb import KB_DIR, Keyboard  # noqa: E402

TOK = re.compile(r'''
    (?P<marker>\\m\{[^}]*\})
  | (?P<setref>\$\[[^\]]+\])
  | (?P<uesc>\\u\{[0-9A-Fa-f ]+\})
  | (?P<esc>\\.)
  | (?P<cls>\[(?:\\.|[^\]])*\])
  | (?P<quant>\{\d,\d\}|\?)
  | (?P<op>[()|^.])
  | (?P<ch>.)
''', re.X | re.S)


def classify(kb, t):
    if t.type == 'backspace':
        return 'backspace', 0
    if t.kind == 'reorder':
        return 'reorder', 0
    src = re.sub(r'\$\{([A-Za-z0-9_-]+)\}', lambda m: 'x' * len(kb.strings.get(m.group(1), 'x')),
                 t.attrs.get('from', ''))
    atoms, regexy = [], False
    for m in TOK.finditer(src):
        k = m.lastgroup
        if k == 'quant' or (k == 'op' and m.group() in '|^'):
            regexy = True
        elif k == 'op' and m.group() == '.':
            atoms.append(('any', None))
        elif k == 'op':
            continue                      # grouping parens
        elif k == 'uesc':
            for _h in m.group()[3:-1].split():
                atoms.append(('ch', None))
        elif k == 'setref':
            atoms.append(('set', m.group()[2:-1]))
        else:
            atoms.append((k, m.group()))
    if regexy:
        return 'regex', 0
    kinds = [a[0] for a in atoms]
    if kinds and kinds[0] == 'marker' and len(atoms) == 2:
        size = 1
        if atoms[1][0] == 'set':
            size = len(kb.sets.get(atoms[1][1], [])) or 1
        elif atoms[1][0] in ('cls', 'any'):
            size = -1                     # open class: expand at build time against repertoire
        return 'deadkey', size
    if kinds and kinds[0] == 'marker' and len(atoms) == 1:
        return 'deadkey', 1               # marker alone (e.g. \m{a} -> x)
    return 'context', 0


def main():
    rows, summary = [], {}
    for path in sorted(glob.glob(os.path.join(KB_DIR, '3.0', '*.xml'))):
        kb = Keyboard(path)
        c = collections.Counter()
        exp = 0
        for t in kb.transforms:
            cl, size = classify(kb, t)
            c[cl] += 1
            exp += max(size, 0)
            rows.append({'file': os.path.basename(path), 'group': t.group, 'type': t.type,
                         'kind': t.kind, 'class': cl, 'from': t.attrs.get('from', t.attrs.get('before', '')),
                         'to': t.attrs.get('to', t.attrs.get('order', ''))})
        summary[os.path.basename(path)] = (c, exp)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'transforms_classified.csv')
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{'file':28} {'deadkey':>7} {'context':>7} {'regex':>5} {'reorder':>7} {'bksp':>4}  deadkey-table-entries")
    for fn, (c, exp) in summary.items():
        print(f"{fn:28} {c['deadkey']:7} {c['context']:7} {c['regex']:5} {c['reorder']:7} {c['backspace']:4}  {exp}")
    print('wrote', os.path.normpath(out))


if __name__ == '__main__':
    main()
