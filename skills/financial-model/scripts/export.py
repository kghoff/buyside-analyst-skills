"""Build the public /financial-model folder from this repo. usage: python3 export.py --out <dir>

The folder's root is the skill (SKILL.md at the top), so `git clone <repo> <skills folder>/financial-model` installs
it. The four skills sit under steps/ with their own folder names, so every relative path their scripts use
(../../../lib, ../../model-historicals/scripts/build.py) resolves unchanged. Only an allow-list is copied. --out must
be new, empty, or a folder this script made before (it holds .financial-model-export).

The whole export is built and checked in a temporary folder first (every source present, no personal term), and only
then put in --out: a failed export leaves --out exactly as it was. A rerun replaces everything in --out except two
things it never touches: .git (the public repo) and a top-level examples/ folder (what the owner adds by hand:
example models, a screenshot). Anything else added by hand is removed. examples/ is not scanned for personal terms.
Publishing (git add / commit / push in that folder) is a separate step the owner does by hand."""
import argparse, glob, json, os, re, shutil, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.realpath(__file__))
SKILL = os.path.dirname(HERE)
ROOT = os.path.normpath(os.path.join(SKILL, "..", ".."))
MARKER = ".financial-model-export"
COLLECT = ["gather.mjs", "sec.mjs", "convert.mjs", "http.mjs", "manifest.mjs", "fiscal.mjs", "only.mjs", "relabel.mjs"]
MODEL_STEPS = {"model-historicals": ["assets/core_template.xlsx"],
               "model-ratios": [],
               "model-kpis": ["reference/dxcm_example/plan.json", "reference/dxcm_example/kpi_plan.json"]}
KEPT = (".git", "examples")                             # in --out, never touched by a rerun
# check-refs.sh's fixed pattern: machine paths and the build's internal stage names (written in pieces so that check
# does not flag this file)
PERSONAL = r"\.claude/(skills|agents)|/Us" + "ers/|" + "|".join(p + n for p in ("phase-", "Phase ") for n in "12")
NOT_SCANNED = {"README.md", "LICENSE"}                  # as in check-refs.sh: they may carry the author and the install line
BLOCKLIST = os.path.join(ROOT, ".refs-blocklist")       # the owner's own terms, one per line; git-ignored


def files():
    """-> [(source path, path inside the export)]"""
    sk = lambda *p: os.path.join(ROOT, "skills", *p)
    out = [(os.path.join(SKILL, "SKILL.md"), "SKILL.md"),
           (os.path.join(SKILL, "giveaway", "README.md"), "README.md"),
           (os.path.join(ROOT, "LICENSE"), "LICENSE"),
           (os.path.join(ROOT, "lib", "settings.py"), "lib/settings.py"),
           (os.path.join(ROOT, "lib", "settings.mjs"), "lib/settings.mjs"),
           (os.path.join(HERE, "preflight.py"), "scripts/preflight.py"),
           (os.path.join(HERE, "plan_build.py"), "scripts/plan_build.py")]
    out += [(sk("collect-documents", "scripts", f), f"steps/collect-documents/scripts/{f}") for f in COLLECT]
    out.append((sk("collect-documents", "NOTES.md"), "steps/collect-documents/NOTES.md"))
    for step, extra in MODEL_STEPS.items():
        out += [(p, f"steps/{step}/scripts/{os.path.basename(p)}") for p in sorted(glob.glob(sk(step, "scripts", "*.py")))]
        out.append((sk(step, "SKILL.md"), f"steps/{step}/STEPS.md"))
        out += [(sk(step, *e.split("/")), f"steps/{step}/{e}") for e in extra]
        # the tests and NOTES.md: when a stranger's filing breaks a script, SKILL.md has Claude fix it there, read
        # NOTES.md first and prove the fix against every earlier company's layout (the tests) before going on
        out += [(sk(step, f), f"steps/{step}/{f}") for f in ("NOTES.md", "pytest.ini")]
        out += [(p, f"steps/{step}/tests/{os.path.relpath(p, sk(step, 'tests')).replace(os.sep, '/')}")
                for p in sorted(glob.glob(sk(step, "tests", "**", "*"), recursive=True))
                if os.path.isfile(p) and "__pycache__" not in p.split(os.sep) and not p.endswith(".pyc")]
    return out


def personal_hits(out, blocklist=BLOCKLIST):
    """Exported files that name a machine path, a build stage name or a term from the blocklist: [(file, term)].
    Every file is read except README.md, LICENSE and binary ones (a NUL byte); an .xlsx is read part by part."""
    terms = [PERSONAL]
    if os.path.exists(blocklist):
        terms += [t.strip() for t in open(blocklist, encoding="utf-8") if t.strip()]
    else:
        print(f"WARNING: no .refs-blocklist at {blocklist}: the export was scanned for machine paths only, not for the "
              "owner's personal terms", file=sys.stderr)
    rx = re.compile("|".join(terms))
    hits = []
    for d, _, fs in os.walk(out):
        if ".git" in d.split(os.sep) or "node_modules" in d.split(os.sep): continue
        for f in fs:
            if f in NOT_SCANNED: continue
            raw = open(os.path.join(d, f), "rb").read()
            if f.endswith(".xlsx"):                 # a workbook is a zip of XML: read its parts (a creator name, a note)
                with zipfile.ZipFile(os.path.join(d, f)) as z:
                    raw = b"\n".join(z.read(n) for n in z.namelist())
            elif b"\0" in raw: continue
            m = rx.search(raw.decode("utf-8", errors="replace"))
            if m: hits.append((os.path.relpath(os.path.join(d, f), out).replace(os.sep, "/"), m.group(0)))
    return hits


def stage(tmp):
    """Write the whole export into the empty folder tmp and check it; raises SystemExit on any fault."""
    for src, rel in files():
        if not os.path.isfile(src): raise SystemExit(f"missing source file: {src}")
        dst = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    deps = json.load(open(os.path.join(ROOT, "skills", "collect-documents", "package.json"), encoding="utf-8"))["dependencies"]
    with open(os.path.join(tmp, "steps", "collect-documents", "package.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "financial-model-collect", "private": True, "type": "module", "dependencies": deps}, f, indent=2)
    with open(os.path.join(tmp, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("node_modules/\npackage-lock.json\n__pycache__/\n.pytest_cache/\n.local_backup/\n.DS_Store\n" + MARKER + "\n")   # the marker is for reruns here, not for the public repo
    open(os.path.join(tmp, MARKER), "w").close()
    hits = personal_hits(tmp)
    if hits:
        raise SystemExit("personal terms in the export (fix the source, then export again):\n" + "\n".join(f"  {f}: {t}" for f, t in hits))


def build(out):
    """-> the number of files written. --out is changed only after the staged export passed every check."""
    if os.path.isdir(out) and [x for x in os.listdir(out) if x != ".git"] and not os.path.exists(os.path.join(out, MARKER)):
        raise SystemExit(f"{out} is not empty and was not made by this script; give a new folder.")
    tmp = tempfile.mkdtemp(prefix="financial-model-export-")
    try:
        stage(tmp)
        n = sum(len(fs) for _, _, fs in os.walk(tmp))
        os.makedirs(out, exist_ok=True)
        for x in os.listdir(out):                  # a rerun replaces everything but KEPT
            if x in KEPT: continue
            p = os.path.join(out, x)
            shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
        for x in os.listdir(tmp):
            shutil.move(os.path.join(tmp, x), os.path.join(out, x))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    n = build(os.path.abspath(os.path.expanduser(a.out)))
    print(f"exported {n} files to {a.out}; publishing is a separate step")
