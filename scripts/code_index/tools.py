"""Check the programs the code index needs and install the missing ones.

    python3 tools.py [--check] [TASK ...]     TASK: query pre build-fw build-host test

`pkx.py setup` runs the same check. `pkx.py pre` and `pkx.py build` call
`ensure()` before they start, so a new session needs no setup step.

Programs come from apt (Debian/Ubuntu, as root or with `sudo -n`). The Python
packages `qmk` and `libclang` are installed with the interpreter that runs this
file, so `build_index.py`, started with the same interpreter, can import them.
Set PK_NO_INSTALL=1 to only report what is missing.
"""
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

LIBCLANG = "libclang==18.1.1"       # the version qmk_firmware's code-index.yml installs
QMK_VENV = Path("/root/.qmk_venv/bin")   # where the web session image has qmk

# Each task and the tools it needs. `pre` needs qmk only to write the generated
# headers; it still runs when qmk is missing.
NEEDS = {
    "query": ["git"],
    "pre": ["git", "arm-gcc", "qmk"],
    "build-fw": ["git", "ctags", "arm-gcc", "qmk", "libclang"],
    "build-fw-symbols": ["git", "ctags"],   # build --variants "": no call graph
    "build-host": ["git"],
    "test": ["git", "gcc", "nm"],   # the libclang tests skip without libclang
}


def _run(argv, **kw):
    """Run a program from the fixed lists in this file (apt-get, sudo, this
    Python with pip); no shell runs."""
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
    return subprocess.run(argv, **kw)


def _is_universal_ctags():
    exe = shutil.which("ctags")
    if not exe:
        return False
    r = _run([exe, "--version"], capture_output=True, text=True)
    return "Universal Ctags" in r.stdout


def _scripts_dirs():
    """This Python's scripts folders: the default one, and the user one that pip
    uses with --user or PIP_USER=1."""
    dirs = [sysconfig.get_path("scripts")]
    try:
        user = sysconfig.get_preferred_scheme("user")
    except AttributeError:                      # Python < 3.10
        user = f"{os.name}_user"
    try:
        dirs.append(sysconfig.get_path("scripts", user))
    except KeyError:
        pass
    return dirs


def qmk_path():
    """The qmk program: in the image's venv, on PATH, or in this Python's scripts
    folders. The venv comes first, as before this module: a qmk earlier on PATH does
    not replace the image's one."""
    for cand in (QMK_VENV / "qmk", shutil.which("qmk"),
                 *(Path(d) / "qmk" for d in _scripts_dirs())):
        # os.path.isfile returns False where Path.is_file raises PermissionError
        # (a non-root user and /root/.qmk_venv).
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            # Absolute: qmk runs in the checkout, where a relative PATH entry
            # names another folder.
            return os.path.abspath(cand)
    return None


def _has_libclang():
    if importlib.util.find_spec("clang") is None:
        return False
    try:
        import clang.cindex as ci
        ci.Index.create()
        return True
    except Exception:  # noqa: BLE001 - a broken install counts as missing
        return False


# name: (check, apt packages, pip requirement)
TOOLS = {
    "git": (lambda: bool(shutil.which("git")), ["git"], None),
    "ctags": (_is_universal_ctags, ["universal-ctags"], None),
    "arm-gcc": (lambda: bool(shutil.which("arm-none-eabi-gcc")),
                ["gcc-arm-none-eabi", "libnewlib-arm-none-eabi"], None),
    "qmk": (lambda: qmk_path() is not None, [], "qmk"),
    "libclang": (_has_libclang, [], LIBCLANG),
    "gcc": (lambda: bool(shutil.which("gcc")), ["gcc"], None),
    "nm": (lambda: bool(shutil.which("nm")), ["binutils"], None),
}


def _log(msg):
    print(f"[pkx] {msg}", file=sys.stderr)


def _apt(pkgs):
    if os.geteuid() == 0:
        pre = []
    elif shutil.which("sudo"):
        pre = ["sudo", "-n"]
    else:
        return f"not root and no sudo: run `apt-get install -y {' '.join(pkgs)}` as root"
    if not shutil.which("apt-get"):
        return f"no apt-get: install {' '.join(pkgs)} with this system's package manager"
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    cmd = pre + ["apt-get", "install", "-y", "-q", *pkgs]
    if _run(cmd, env=env, capture_output=True, text=True).returncode == 0:
        return None
    # An empty or old package list does not know the package yet.
    _run(pre + ["apt-get", "update", "-q"], env=env, capture_output=True, text=True)
    r = _run(cmd, env=env, capture_output=True, text=True)
    return None if r.returncode == 0 else (r.stderr.strip().splitlines() or ["apt-get failed"])[-1]


def _pip(req):
    base = [sys.executable, "-m", "pip", "install", "-q", req]
    # `python -m` searches the working directory first: run from this script's
    # folder, so a pip.py in the user's working directory is not imported.
    here = os.path.dirname(os.path.abspath(__file__))
    r = _run(base, cwd=here, capture_output=True, text=True)
    if r.returncode and "externally-managed" in (r.stderr + r.stdout):
        r = _run(base + ["--break-system-packages"], cwd=here, capture_output=True, text=True)
    return None if r.returncode == 0 else (r.stderr.strip().splitlines() or ["pip failed"])[-1]


def install(name):
    """Install one tool. Returns None, or why it failed."""
    _check, apt, pip = TOOLS[name]
    err = _apt(apt) if apt else _pip(pip)
    importlib.invalidate_caches()
    return err


def ensure(names, install_missing=None):
    """Check the tools and install the missing ones. Returns {name: why} for each
    tool that is still missing."""
    if install_missing is None:
        install_missing = os.environ.get("PK_NO_INSTALL", "") in ("", "0")
    missing = {}
    for name in dict.fromkeys(names):
        check = TOOLS[name][0]
        if check():
            continue
        if not install_missing:
            missing[name] = "missing (not installed: --check or PK_NO_INSTALL=1)"
            continue
        _log(f"{name} is missing; installing it")
        err = install(name)
        if err is None and check():
            _log(f"{name} installed")
            continue
        missing[name] = err or "installed, but the check still fails"
    return missing


def needs(*tasks):
    return [n for t in tasks for n in NEEDS[t]]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tasks", nargs="*", metavar="TASK", help=", ".join(NEEDS))
    ap.add_argument("--check", action="store_true", help="report only, install nothing")
    a = ap.parse_args()
    bad = [t for t in a.tasks if t not in NEEDS]
    if bad:
        ap.error(f"unknown task {', '.join(bad)}; choose from {', '.join(NEEDS)}")
    sys.exit(report(a.tasks or list(NEEDS), install_missing=False if a.check else None))


def report(tasks, install_missing=None):
    names = needs(*tasks)
    missing = ensure(names, install_missing=install_missing)
    for name in dict.fromkeys(names):
        print(f"{name}\t{'MISSING: ' + missing[name] if name in missing else 'ok'}")
    return 1 if missing else 0


if __name__ == "__main__":
    main()
