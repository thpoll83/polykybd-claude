# Route B test on Windows

⚠️ Only for a throw-away machine: `win32k.sys` reads the generated file.

- `mkdll.py` writes the layout DLL (`x64`, `arm64`, or `x86` for `SysWOW64`) with the
  Python standard library only.
- `win_test.py` (administrator) installs it, checks 17 key results with `ToUnicodeEx`,
  types into an edit control with `SendInput`, then updates and removes the layout.
  Optional argument: a second Python of another architecture.
