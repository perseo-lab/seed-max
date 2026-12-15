#!/usr/bin/env python3
"""
verify_simulator.py - check that the simulator runs the published Seed Max code.

Compares every file of the Seed Max tree shipped in the simulator (py-lib.json for the
sources, files.json + res/ for fonts and images) with the same file at a tag of a clone of
https://github.com/perseo-lab/seed-max. Standard library only, no network.

Usage:  python3 verify_simulator.py <clone of perseo-lab/seed-max> [tag, default v6.0]
Run it from the simulator folder (next to py-lib.json).
"""
import json
import os
import subprocess
import sys


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True).stdout


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    repo, tag = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "v6.0")
    here = os.path.dirname(os.path.abspath(__file__))
    lib = json.load(open(os.path.join(here, "py-lib.json"), encoding="utf-8"))
    files = json.load(open(os.path.join(here, "files.json"), encoding="utf-8"))

    def unpack(v):
        import base64
        return base64.b64decode(v[4:]) if v.startswith("b64:") else v.encode("utf-8")

    shipped = {}
    for path, v in lib.items():
        if path.startswith("/sim/src/"):
            shipped[path[len("/sim/"):]] = unpack(v)
    for f in files:
        if f["path"].startswith("/sim/src/"):
            shipped[f["path"][len("/sim/"):]] = open(os.path.join(here, f["url"]), "rb").read()

    manifest = json.loads(lib["/sim/MANIFEST.json"])
    tree = git(repo, "rev-parse", tag + "^{tree}").decode().strip()
    print("tag %s: tree %s" % (tag, tree))
    print("simulator built from tree %s: %s" % (manifest["tree"], "same" if manifest["tree"] == tree else "DIFFERENT"))

    in_tag = set(git(repo, "ls-tree", "-r", "--name-only", tag, "src/seedsigner").decode().split("\n")) - {""}
    same = differ = 0
    bad = []
    for path, data in sorted(shipped.items()):
        if path.endswith("messages.mo"):
            continue          # compiled at build time from messages.po (pybabel compile --use-fuzzy)
        try:
            ref = git(repo, "show", "%s:%s" % (tag, path))
        except subprocess.CalledProcessError:
            bad.append("not in the tag: " + path)
            continue
        if ref == data:
            same += 1
        else:
            differ += 1
            bad.append("DIFFERENT: " + path)
    print("files of the tree in the simulator: %d identical to the tag, %d different" % (same, differ))
    missing = sorted(p for p in in_tag - set(shipped)
                     if "seedsigner-translations" not in p and not p.endswith(".pyc"))
    if missing:
        print("in the tag but not in the simulator (not needed to run it): %d, e.g. %s" % (len(missing), missing[:3]))
    for line in bad:
        print("  " + line)
    others = sorted(p for p in lib if not p.startswith("/sim/src/"))
    print("not from the tree: the simulator layer (/sim/sim_*.py) and the libraries (embit, qrcode, urtypes, Pillow), %d files" % len(others))
    ok = not bad and manifest["tree"] == tree
    print("RESULT:", "the simulator runs the code of %s" % tag if ok else "DIFFERENCES FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
