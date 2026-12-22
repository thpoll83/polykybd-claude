"""Throwaway CLDR Keyboard 3.0 parser (investigation prototype, not production code).

Covers what the PolyKybd investigation needs: imports, implied keys and forms,
string/set/uset variables, \\u{...} escapes, ${var} substitution, markers,
displays/displayOptions, hardware layers and transforms. Spec: CLDR tr35-keyboards.md.
"""
from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
CLDR = os.environ.get('CLDR_DIR', os.path.join(HERE, '..', 'ext', 'cldr'))
KB_DIR = os.path.join(CLDR, 'keyboards')
IMPORT_DIR = os.path.join(KB_DIR, 'import')

MARKER_RE = re.compile(r'\\m\{([^}]*)\}')
UESC_RE = re.compile(r'\\u\{([0-9A-Fa-f ]+)\}')
STRVAR_RE = re.compile(r'\$\{([A-Za-z0-9_-]+)\}')
# Private-use stand-in for a marker inside a resolved string: U+F0000 + index.
MARKER_BASE = 0xF0000


def _strip_ns(root):
    for el in root.iter():
        if isinstance(el.tag, str) and '}' in el.tag:
            el.tag = el.tag.split('}', 1)[1]
    return root


def _load_xml(path):
    return _strip_ns(ET.parse(path).getroot())


def _import_path(imp, here):
    base, path = imp.get('base'), imp.get('path')
    if base == 'cldr':
        # path is "<version>/<file>"; CLDR ships one copy in keyboards/import/.
        return os.path.join(IMPORT_DIR, path.split('/', 1)[1])
    return os.path.normpath(os.path.join(os.path.dirname(here), path))


def _expand_imports(parent, here, log):
    """Replace <import> children with the imported root's children (recursive)."""
    out = []
    for ch in list(parent):
        if ch.tag == 'import':
            p = _import_path(ch, here)
            if not os.path.exists(p):
                log.append(f'import not found: {ch.attrib}')
                continue
            root = _load_xml(p)
            _expand_imports(root, p, log)
            out.extend(list(root))
        else:
            _expand_imports(ch, here, log)
            out.append(ch)
    for ch in list(parent):
        parent.remove(ch)
    for ch in out:
        parent.append(ch)


def unescape(s: str) -> str:
    """\\u{41 42} -> 'AB' (spec: Escaping / UTS18 hex notation)."""
    return UESC_RE.sub(lambda m: ''.join(chr(int(h, 16)) for h in m.group(1).split()), s)


@dataclass
class Key:
    id: str
    output: str | None = None      # resolved, markers kept as \m{name}
    layer_id: str | None = None
    gap: bool = False
    long_press: list = field(default_factory=list)
    multi_tap: list = field(default_factory=list)
    flick: str | None = None


@dataclass
class Layer:
    id: str | None
    modifiers: str | None
    rows: list  # list[list[keyId]]


@dataclass
class Transform:
    group: int
    type: str          # simple | backspace
    kind: str          # transform | reorder
    attrs: dict


class Keyboard:
    def __init__(self, path):
        self.path = path
        self.log: list[str] = []
        root = _load_xml(path)
        _expand_imports(root, path, self.log)
        self.root = root
        self.locale = root.get('locale')
        self.conforms_to = root.get('conformsTo')
        self.draft = root.get('draft')
        info = root.find('info')
        self.info = dict(info.attrib) if info is not None else {}
        self._variables()
        self._keys()
        self._displays()
        self._forms()
        self._layers()
        self._transforms()

    # -- variables -------------------------------------------------------
    def _variables(self):
        self.strings, self.sets, self.usets = {}, {}, {}
        v = self.root.find('variables')
        if v is None:
            return
        for el in v:
            vid, val = el.get('id'), el.get('value', '')
            if el.tag == 'string':
                self.strings[vid] = self.subst(val)
            elif el.tag == 'set':
                items = []
                for x in val.split():
                    m = re.fullmatch(r'\$\[([A-Za-z0-9_-]+)\]', x)
                    items += self.sets.get(m.group(1), []) if m else [self.subst(x)]
                self.sets[vid] = items
            elif el.tag == 'uset':
                self.usets[vid] = val

    def subst(self, s: str | None) -> str | None:
        if s is None:
            return None
        s = STRVAR_RE.sub(lambda m: self.strings.get(m.group(1), m.group(0)), s)
        return unescape(s)

    # -- keys --------------------------------------------------------------
    def _keys(self):
        self.keys: dict[str, Key] = {}
        implied = _load_xml(os.path.join(IMPORT_DIR, 'keys-Latn-implied.xml'))
        for el in implied:
            if el.tag == 'key':
                self.keys[el.get('id')] = Key(el.get('id'), self.subst(el.get('output')))
        self.keys.setdefault('gap', Key('gap', gap=True))
        self.keys.setdefault('space', Key('space', ' '))
        ks = self.root.find('keys')
        if ks is None:
            return
        for el in ks.iter('key'):
            self.keys[el.get('id')] = Key(
                el.get('id'), self.subst(el.get('output')), el.get('layerId'),
                el.get('gap') == 'true', (el.get('longPressKeyIds') or '').split(),
                (el.get('multiTapKeyIds') or '').split(), el.get('flickId'))

    # -- displays ----------------------------------------------------------
    def _displays(self):
        self.display_by_output, self.display_by_keyid = {}, {}
        self.base_character = '\u25cc'
        self.has_displays = False
        d = self.root.find('displays')
        if d is None:
            return
        self.has_displays = True
        for el in d:
            if el.tag == 'display':
                disp = self.subst(el.get('display'))
                if el.get('output') is not None:
                    self.display_by_output[self.subst(el.get('output'))] = disp
                if el.get('keyId') is not None:
                    self.display_by_keyid[el.get('keyId')] = disp
            elif el.tag == 'displayOptions' and el.get('baseCharacter'):
                self.base_character = self.subst(el.get('baseCharacter'))

    # -- forms / layers ----------------------------------------------------
    def _forms(self):
        self.forms = {}
        implied = _load_xml(os.path.join(IMPORT_DIR, 'scanCodes-implied.xml'))
        fs = list(implied)
        own = self.root.find('forms')
        if own is not None:
            fs += list(own)
        for f in fs:
            if f.tag == 'form':
                self.forms[f.get('id')] = [[int(c, 16) for c in sc.get('codes').split()]
                                           for sc in f.findall('scanCodes')]

    def _layers(self):
        self.layer_sets = []   # list of (formId, minDeviceWidth, [Layer])
        for ls in self.root.findall('layers'):
            layers = [Layer(l.get('id'), l.get('modifiers'),
                            [r.get('keys').split() for r in l.findall('row')])
                      for l in ls.findall('layer')]
            self.layer_sets.append((ls.get('formId'), ls.get('minDeviceWidth'), layers))

    @property
    def hardware(self):
        for form, _w, layers in self.layer_sets:
            if form != 'touch':
                return form, layers
        return None, []

    # -- transforms --------------------------------------------------------
    def _transforms(self):
        self.transforms: list[Transform] = []
        g = 0
        for ts in self.root.findall('transforms'):
            for tg in ts.findall('transformGroup'):
                g += 1
                for el in tg:
                    if el.tag in ('transform', 'reorder'):
                        self.transforms.append(Transform(g, ts.get('type'), el.tag, dict(el.attrib)))

    # -- helpers -----------------------------------------------------------
    def markers(self) -> set:
        found = set()
        for k in self.keys.values():
            if k.output:
                found |= set(MARKER_RE.findall(k.output))
        for t in self.transforms:
            for a in ('from', 'to', 'before'):
                found |= set(MARKER_RE.findall(self.subst(t.attrs.get(a, '')) or ''))
        return found

    def display_for(self, key: Key, base_char: str | None = None) -> str | None:
        """Keytop text per spec: display by keyId, else by output, else output.
        A leading combining mark gets the base character (U+25CC or displayOptions)."""
        import unicodedata
        if key.id in self.display_by_keyid:
            return self.display_by_keyid[key.id]
        if key.output is not None and key.output in self.display_by_output:
            return self.display_by_output[key.output]
        if key.output is None:
            return None
        out = key.output
        if MARKER_RE.search(out):
            return None   # a bare marker has no visible form unless a display names it
        if out and unicodedata.category(out[0]).startswith('M'):
            out = (base_char or self.base_character) + out
        return out
