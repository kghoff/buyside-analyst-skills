"""The export becomes a public repo that strangers clone. A personal path, a missing script or a file reaching back
into the full toolkit cannot be taken back once it is pushed, and a broken path means a first run that fails in
front of the one person the skill was sent to."""
import json, os, re, shutil, subprocess, sys
import pytest
import export

ROOT = export.ROOT
STAGES = ("model-historicals", "model-ratios", "model-kpis")
# every file Claude follows as instructions, with the folder its own relative paths start from
INSTRUCTIONS = {"SKILL.md": "", **{f"steps/{s}/STEPS.md": f"steps/{s}" for s in STAGES}}


@pytest.fixture(scope="session")
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp("giveaway")
    export.build(str(d))
    return str(d)


def rel_files(out):
    return sorted(os.path.relpath(os.path.join(d, f), out).replace(os.sep, "/")
                  for d, _, fs in os.walk(out) for f in fs)


def tree(d):
    """{relative path: bytes} of everything under d: what 'exactly as it was' means."""
    return {f: open(os.path.join(d, f), "rb").read() for f in rel_files(str(d))}


def test_the_root_is_the_skill(out):
    for f in ("SKILL.md", "README.md", "LICENSE", "lib/settings.py", "lib/settings.mjs", "scripts/preflight.py", "scripts/plan_build.py"):
        assert os.path.isfile(os.path.join(out, f)), f
    assert open(os.path.join(out, "SKILL.md"), encoding="utf-8").read().startswith("---\nname: financial-model\n")


def test_nothing_ships_that_needs_chrome_a_key_or_the_full_toolkit(out):
    names = {os.path.basename(f) for f in rel_files(out)}
    assert not names & {"transcripts.mjs", "render.mjs", "slides.mjs", "inbox.mjs", "peer_docs.mjs", "sheet2md.py", "export.py"}
    assert not [f for f in rel_files(out) if "__tests__" in f or f.endswith(".pyc") or "__pycache__" in f or "node_modules" in f]


def test_each_stage_ships_its_tests_and_notes_for_fixing_a_script_on_the_users_machine(out):
    # SKILL.md has the stranger's Claude fix a script that misreads a new layout, read the stage's NOTES.md first,
    # then prove the fix against every earlier company's layout: those layouts are the stage's tests. Without them a
    # fix for one filing can silently break the next company's. The collector's tests need vitest (a dev install),
    # so they stay behind; its NOTES.md ships.
    for s in STAGES:
        for f in ("NOTES.md", "pytest.ini", "tests/conftest.py"):
            assert os.path.isfile(os.path.join(out, "steps", s, *f.split("/"))), (s, f)
        assert len([f for f in rel_files(out) if f.startswith(f"steps/{s}/tests/test_")]) >= 10, s
    assert os.path.isfile(os.path.join(out, "steps", "collect-documents", "NOTES.md"))


@pytest.mark.slow
def test_the_shipped_tests_pass_inside_the_export(out, tmp_path):
    # the fix rule says "every test must pass" before going on: a test that fails out of the box (one reaching for a
    # file only the full toolkit has) would stop a stranger's fix for nothing
    env = {**os.environ, "PYTHONUTF8": "1", "BUYSIDE_SETTINGS": str(tmp_path / "no-settings.json"), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONPATH", None)
    for s in STAGES:
        r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-m", "not slow", "-p", "no:cacheprovider"],
                           cwd=os.path.join(out, "steps", s), capture_output=True, text=True, env=env)
        assert r.returncode == 0, f"{s}: {r.stdout[-1500:]}"


def test_only_one_skill_is_listed_by_claude_code(out):
    assert [f for f in rel_files(out) if os.path.basename(f) == "SKILL.md"] == ["SKILL.md"]
    for step in STAGES:
        assert os.path.isfile(os.path.join(out, "steps", step, "STEPS.md"))


def test_the_node_packages_are_the_three_runtime_ones(out):
    pkg = json.load(open(os.path.join(out, "steps", "collect-documents", "package.json")))
    assert sorted(pkg["dependencies"]) == ["cheerio", "turndown", "turndown-plugin-gfm"] and "devDependencies" not in pkg


def test_every_static_import_resolves_inside_the_export(out):
    for f in rel_files(out):
        if not f.endswith(".mjs"): continue
        src = open(os.path.join(out, f), encoding="utf-8").read()
        for target in re.findall(r"^(?:import|export)[^\n]*?from '(\.{1,2}/[^']+)'", src, re.M):
            p = os.path.normpath(os.path.join(out, os.path.dirname(f), target))
            assert p.startswith(out) and os.path.isfile(p), f"{f} imports {target}"


def test_only_a_full_run_reaches_the_two_files_left_out(out):
    # render.mjs needs Chrome and transcripts.mjs a paid key, so neither ships. gather.mjs loads them with
    # import('./x.mjs') at the moment of use; if a base run reached one, a stranger's first collect would die
    # half-way with "Cannot find module". Any other missing target is a file the allow-list forgot.
    missing = set()
    for f in rel_files(out):
        if not f.endswith(".mjs"): continue
        src = open(os.path.join(out, f), encoding="utf-8").read()
        for target in re.findall(r"import\(\s*['\"](\.{1,2}/[^'\"]+)['\"]\s*\)", src):
            if not os.path.isfile(os.path.normpath(os.path.join(out, os.path.dirname(f), target))):
                missing.add((os.path.basename(f), target))
    assert missing == {("gather.mjs", "./render.mjs"), ("gather.mjs", "./transcripts.mjs")}
    # A textual check of the guards (running a base run would need the network): the render import comes after
    # writeMdAndPdf's "base run returns here" line, and the transcripts import is the first line inside the loop
    # over the call window, which only.mjs' baseSelection empties for a base run.
    g = open(os.path.join(out, "steps", "collect-documents", "scripts", "gather.mjs"), encoding="utf-8").read()
    fn = g[g.index("async function writeMdAndPdf"):g.index("import('./render.mjs')")]
    assert re.search(r"if \(baseRun\) return\b", fn) and fn.count("async function") == 1
    assert re.search(r"if \(sel\.window\.length\) \{\n[^\n]*import\('\./transcripts\.mjs'\)", g)
    assert re.search(r"if \(baseRun\) sel = baseSelection\(sel\)", g)
    only = open(os.path.join(out, "steps", "collect-documents", "scripts", "only.mjs"), encoding="utf-8").read()
    assert re.search(r"function baseSelection\(sel\) \{\s*return \{ \.\.\.sel, window: \[\]", only)


MENTION = re.compile(r"[^\s`\"'()\[\],;:]*[\w-]+\.(?:py|mjs)\b")


def resolve(token, home, shipped):
    """Where a script named in an instruction file must sit in the export. home: the folder that file's own
    relative paths start from ('' for the root SKILL.md, steps/<stage> for a stage file)."""
    t = token.split(">/")[-1]                               # <this skill's folder>/scripts/x.py -> scripts/x.py
    for var, base in (("$SKILLS/../", ""), ("$STEPS/../", ""), ("$SKILLS/", "steps/"), ("$STEPS/", "steps/"),
                      ("$BASE/", ""), ("$SK/", f"{home}/scripts/")):
        if t.startswith(var): return base + t[len(var):]
    if "/" in t: return f"{home}/{t}".lstrip("/")           # scripts/modfill.py: read from the stage's folder
    if home: return f"{home}/scripts/{t}"                   # a bare name in a stage file is that stage's script
    hits = [f for f in shipped if os.path.basename(f) == t]  # the root names other stages' scripts in prose
    return hits[0] if hits else f"scripts/{t}"


def test_every_script_the_instructions_name_is_shipped(out):
    # Claude runs what the instructions name. The stage files write "$SK/x.py" and "scripts/x.py" far more often
    # than "$SKILLS/...", and SKILL.md maps each to $STEPS/<stage>/...; a name with no file there is a command
    # that fails in the middle of a stranger's first run.
    shipped, n = rel_files(out), 0
    for doc, home in INSTRUCTIONS.items():
        text = open(os.path.join(out, doc), encoding="utf-8").read()
        for token in sorted(set(MENTION.findall(text))):
            if token.endswith("test_local_fixes.py"): continue      # the file the fix rule has Claude create
            assert resolve(token, home, shipped) in shipped, f"{doc} names {token}"
            n += 1
    assert n >= 30         # the pattern still finds the mentions (38 when written)
    assert resolve("$SK/extract.py", "steps/model-kpis", shipped) == "steps/model-kpis/scripts/extract.py"   # the right stage, not any


def test_the_assets_the_stages_read_are_shipped(out):
    # build.py --template: without the template Stage 2 cannot write a model at all
    assert os.path.isfile(os.path.join(out, "steps", "model-historicals", "assets", "core_template.xlsx"))
    # model-kpis' stage file says to start plan.json from the first and points at both as the worked example:
    # without them the non-GAAP and operating-metric plans are written from nothing
    for f in ("plan.json", "kpi_plan.json"):
        assert os.path.isfile(os.path.join(out, "steps", "model-kpis", "reference", "dxcm_example", f)), f
    # and every assets/... or reference/....<ext> file a stage file names is there
    for doc, home in INSTRUCTIONS.items():
        text = open(os.path.join(out, doc), encoding="utf-8").read()
        for path in set(re.findall(r"\b((?:assets|reference)/[\w./-]+\.\w+)", text)):
            assert home and os.path.isfile(os.path.join(out, home, path)), f"{doc} names {path}"


def test_every_python_module_imports_inside_the_export(out, tmp_path):
    # A stranger has only the export. A module that imports something left behind in the full toolkit fails on
    # its first command; and model-ratios' roles.py loads model-historicals' build.py by path across steps/.
    env = {**os.environ, "PYTHONUTF8": "1", "BUYSIDE_SETTINGS": str(tmp_path / "no-settings.json"),
           "HOME": str(tmp_path), "USERPROFILE": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONPATH", None)
    folders = ["scripts", "lib"] + [f"steps/{s}/scripts" for s in STAGES]
    seen = 0
    for folder in folders:
        mods = sorted(f[:-3] for f in os.listdir(os.path.join(out, folder)) if f.endswith(".py"))
        seen += len(mods)
        code = ("import importlib, sys\nsys.path.insert(0, sys.argv[1])\n"
                "for m in sys.argv[2:]:\n    importlib.import_module(m)\n")
        r = subprocess.run([sys.executable, "-c", code, os.path.join(out, folder), *mods],
                           capture_output=True, text=True, env=env, cwd=str(tmp_path))
        assert r.returncode == 0, f"{folder}: {r.stderr[-800:]}"
    assert seen == len([f for f in rel_files(out) if f.endswith(".py") and "/tests/" not in f])   # no module skipped
    assert "roles" in [f[:-3] for f in os.listdir(os.path.join(out, "steps", "model-ratios", "scripts"))]


def test_no_personal_terms_or_machine_paths(out):
    assert export.personal_hits(out) == []


def test_the_personal_scan_finds_what_is_planted(out, tmp_path, capsys):
    # The scan is the last thing between the owner's machine and a public repo. It has to see every text file,
    # whatever its extension, and say so when it runs without the owner's own terms.
    d = tmp_path / "copy"
    shutil.copytree(out, d, symlinks=True, ignore=shutil.ignore_patterns("node_modules"))
    machine = "/Us" + "ers/someone/Desktop"
    (d / "steps" / "model-kpis" / "scripts" / "notes.txt").write_text(f"see {machine}\n", encoding="utf-8")
    (d / "steps" / "collect-documents" / "run.sh").write_text("# Zebrafund internal\n", encoding="utf-8")
    (d / "steps" / "model-ratios" / "STEPS.md").write_text("built in Phase " + "2\n", encoding="utf-8")
    (d / "README.md").write_text(f"{machine} Zebrafund\n", encoding="utf-8")     # may carry the install line
    (d / "LICENSE").write_text("Zebrafund\n", encoding="utf-8")                  # may carry the author
    bl = tmp_path / "blocklist"
    bl.write_text("Zebrafund\n", encoding="utf-8")
    hits = export.personal_hits(str(d), blocklist=str(bl))
    assert sorted(hits) == [("steps/collect-documents/run.sh", "Zebrafund"), ("steps/model-kpis/scripts/notes.txt", "/Us" + "ers/"),
                            ("steps/model-ratios/STEPS.md", "Phase " + "2")]
    assert "blocklist" not in capsys.readouterr().err
    # without the owner's list the scan still runs, but says on stderr that it is not the full one
    hits = export.personal_hits(str(d), blocklist=str(tmp_path / "absent"))
    assert ("steps/collect-documents/run.sh", "Zebrafund") not in hits and len(hits) == 2
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "WARNING" in err and ".refs-blocklist" in err


def test_the_personal_scan_reads_inside_a_workbook(tmp_path):
    # an .xlsx is a zip, so its bytes hold a NUL and a plain read skips it; a name in its document properties or a
    # cell would then reach the public repo unseen
    import zipfile
    d = tmp_path / "x"; d.mkdir()
    with zipfile.ZipFile(d / "t.xlsx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("docProps/core.xml", "<cp:coreProperties><dc:creator>Zebrafund</dc:creator></cp:coreProperties>")
    bl = tmp_path / "blocklist"; bl.write_text("Zebrafund\n", encoding="utf-8")
    assert export.personal_hits(str(d), blocklist=str(bl)) == [("t.xlsx", "Zebrafund")]


def test_the_owners_own_blocklist_is_what_a_real_export_uses():
    # personal_hits' default must be the repo's git-ignored list, or a real export silently scans without it
    assert os.path.normpath(export.BLOCKLIST) == os.path.join(ROOT, ".refs-blocklist")


def test_gather_loads_without_the_files_left_out(out):
    # the three packages come from the repo's own install (a junction on Windows needs no admin rights)
    os.symlink(os.path.join(ROOT, "skills", "collect-documents", "node_modules"),
               os.path.join(out, "steps", "collect-documents", "node_modules"), target_is_directory=True)
    r = subprocess.run(["node", os.path.join(out, "steps", "collect-documents", "scripts", "gather.mjs")], capture_output=True, text=True)
    assert r.returncode == 1 and "usage" in r.stderr, r.stderr      # it loaded and asked for a ticker


def test_the_python_helpers_find_their_folders_in_the_export(out, tmp_path):
    # HOME is a temp folder: locate.py searches the Desktop, Downloads, Documents and the home folder, and a test
    # must neither read the owner's research nor depend on what is in it.
    env = {**os.environ, "PYTHONUTF8": "1", "BUYSIDE_SETTINGS": str(tmp_path / "no-settings.json"),
           "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)}
    r = subprocess.run([sys.executable, os.path.join(out, "scripts", "preflight.py")], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert "sec contact" in [p["what"] for p in json.loads(r.stdout)["problems"]]
    r = subprocess.run([sys.executable, os.path.join(out, "steps", "model-historicals", "scripts", "locate.py"), "--ticker", "ZZZZ"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr                                # lib/settings.py found three folders up
    assert json.loads(r.stdout) == {"status": "gather", "candidates": [], "best": None}   # and nothing of the owner's was searched


def test_it_refuses_to_write_into_a_folder_it_did_not_make(tmp_path):
    (tmp_path / "notes.txt").write_text("mine")
    with pytest.raises(SystemExit):
        export.build(str(tmp_path))
    assert (tmp_path / "notes.txt").read_text() == "mine"


def test_a_rerun_keeps_the_repo_and_the_owners_examples(tmp_path):
    # --out is the public repo's working folder. The owner adds example models and screenshots under examples/ by
    # hand; a rerun that wiped them (or .git) would lose work that exists nowhere else.
    d = tmp_path / "pub"
    n = export.build(str(d))
    (d / ".git").mkdir(); (d / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (d / "examples").mkdir(); (d / "examples" / "AAPL_model.xlsx").write_bytes(b"PK\x03\x04model")
    (d / "steps" / "old_script.py").write_text("# dropped from the allow-list since the last export\n")
    assert export.build(str(d)) == n
    assert (d / ".git" / "HEAD").read_text() == "ref: refs/heads/main\n"
    assert (d / "examples" / "AAPL_model.xlsx").read_bytes() == b"PK\x03\x04model"
    assert not (d / "steps" / "old_script.py").exists()          # everything else is replaced, so nothing stale ships
    # the count printed to the owner is what is on disk, less what the rerun kept
    assert n == len([f for f in rel_files(str(d)) if not f.startswith((".git/", "examples/"))])


def test_the_exported_gitignore_keeps_installs_out_of_the_public_repo(tmp_path):
    # the first run does npm install inside the clone; a stranger's (or the owner's) lock file and packages must
    # never show up as changes to commit
    export.build(str(tmp_path / "pub"))
    lines = (tmp_path / "pub" / ".gitignore").read_text().split()
    assert {"node_modules/", "package-lock.json", "__pycache__/", export.MARKER} <= set(lines)


@pytest.mark.parametrize("fault", ["missing source", "personal term"])
def test_a_failed_export_leaves_the_folder_as_it_was(tmp_path, monkeypatch, fault):
    # A half-replaced folder could be committed and pushed as if it were a full export. Everything is built and
    # checked somewhere else first; --out changes only when the whole export is good.
    d = tmp_path / "pub"
    export.build(str(d))
    (d / ".git").mkdir(); (d / ".git" / "HEAD").write_text("x")
    (d / "examples").mkdir(); (d / "examples" / "shot.png").write_bytes(b"\x89PNG\x00")
    before = tree(d)
    good = export.files()
    if fault == "missing source":
        bad = (str(tmp_path / "gone.py"), "steps/model-kpis/scripts/zz_gone.py")      # sorts last: the rest is copied first
    else:
        (tmp_path / "leak.py").write_text("P = '/Us" + "ers/someone'\n")
        bad = (str(tmp_path / "leak.py"), "steps/model-kpis/scripts/zz_leak.py")
    monkeypatch.setattr(export, "files", lambda: good + [bad])
    with pytest.raises(SystemExit):
        export.build(str(d))
    assert tree(d) == before
