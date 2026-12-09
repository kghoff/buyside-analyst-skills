"""The people this skill is given to have never set up a research toolkit. Each thing a first run can lack must
come back as one plain problem with the exact fix, never as a stack trace from the middle of a model build."""
import json, os, subprocess, sys
import pytest
from preflight import problems, node_fix, set_contact, read_settings

OK = dict(openpyxl=True, node_modules=True, node_major=22, contact="Jane Doe jane@fund.com")


def whats(**changed):
    return [p["what"] for p in problems(platform="darwin", collect_dir="/x/collect-documents", python="python3", **{**OK, **changed})]


def test_a_ready_machine_has_no_problems():
    assert whats() == []


def test_each_missing_piece_is_its_own_problem():
    assert whats(openpyxl=False) == ["openpyxl"]
    assert whats(node_modules=False) == ["node packages"]
    assert whats(node_major=16) == ["node"]
    assert whats(contact="") == ["sec contact"]


def test_the_fix_names_the_python_that_was_found_and_the_folder_to_install_into():
    p = problems(platform="win32", collect_dir="C:/s/collect-documents", python="py -3", **{**OK, "openpyxl": False, "node_modules": False})
    assert p[0]["fix"] == "py -3 -m pip install openpyxl"
    assert p[1]["fix"] == 'npm install --omit=dev --prefix "C:/s/collect-documents"'


def test_a_contact_naming_github_is_refused_because_the_sec_blocks_it():
    assert whats(contact="me me@github.com") == ["sec contact"]


def test_node_install_advice_follows_the_platform():
    assert "winget install OpenJS.NodeJS.LTS" in node_fix("win32")
    assert "brew install node" in node_fix("darwin") and "nodejs.org" in node_fix("darwin")


def test_set_contact_keeps_the_other_settings(tmp_path):
    f = tmp_path / "cfg" / "settings.json"
    f.parent.mkdir()
    f.write_text(json.dumps({"research_dir": "~/R"}), encoding="utf-8")
    set_contact(str(f), "Jane Doe jane@fund.com")
    assert json.loads(f.read_text(encoding="utf-8")) == {"research_dir": "~/R", "sec_contact": "Jane Doe jane@fund.com"}


def test_set_contact_creates_the_settings_file_and_its_folder(tmp_path):
    f = tmp_path / "new" / "settings.json"
    set_contact(str(f), "Jane Doe jane@fund.com")
    assert json.loads(f.read_text(encoding="utf-8")) == {"sec_contact": "Jane Doe jane@fund.com"}


# A settings file someone edited by hand and broke (a missing comma) is a first-run problem like any other: the user
# needs the file's path and what to do, not a JSONDecodeError traceback.
def test_a_settings_file_that_is_not_valid_json_is_a_problem_naming_the_file(tmp_path):
    f = tmp_path / "settings.json"
    f.write_text('{"sec_contact": "Jane Doe jane@fund.com",}', encoding="utf-8")
    data, bad = read_settings(str(f))
    assert data == {} and bad
    p = problems(platform="darwin", collect_dir="/x/collect-documents", python="python3", **OK, settings_error=(str(f), bad))
    assert [x["what"] for x in p] == ["settings file"]       # and no "sec contact" problem: the contact could not be read, not absent
    assert str(f).replace(os.sep, "/") in p[0]["fix"] and "correct" in p[0]["fix"] and "delete" in p[0]["fix"]


def test_a_readable_or_absent_settings_file_is_no_problem(tmp_path):
    f = tmp_path / "settings.json"
    assert read_settings(str(f)) == ({}, None)
    f.write_text('{"sec_contact": "Jane Doe jane@fund.com"}', encoding="utf-8")
    assert read_settings(str(f)) == ({"sec_contact": "Jane Doe jane@fund.com"}, None)


def test_set_contact_refuses_a_settings_file_it_cannot_read_and_leaves_it_alone(tmp_path):
    # overwriting it would silently throw away the user's other settings (research_dir)
    f = tmp_path / "settings.json"
    broken = '{"research_dir": "~/R",}'
    f.write_text(broken, encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        set_contact(str(f), "Jane Doe jane@fund.com")
    assert str(f).replace(os.sep, "/") in str(e.value) and "Traceback" not in str(e.value)
    assert f.read_text(encoding="utf-8") == broken


def test_the_command_reports_a_broken_settings_file_instead_of_crashing(tmp_path):
    f = tmp_path / "settings.json"
    f.write_text("{not json", encoding="utf-8")
    script = os.path.join(os.path.dirname(__file__), "..", "scripts", "preflight.py")
    r = subprocess.run([sys.executable, script], capture_output=True, text=True,
                       env={**os.environ, "BUYSIDE_SETTINGS": str(f), "PYTHONUTF8": "1"})
    assert r.returncode == 0 and "Traceback" not in r.stderr, r.stderr
    out = json.loads(r.stdout)
    assert out["ok"] is False and "settings file" in [p["what"] for p in out["problems"]]


def test_an_incomplete_install_says_so_in_one_sentence(tmp_path):
    # the script alone, without the settings reader and the collector beside it: a half-copied skill folder
    src = os.path.join(os.path.dirname(__file__), "..", "scripts", "preflight.py")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "preflight.py").write_text(open(src, encoding="utf-8").read(), encoding="utf-8")
    r = subprocess.run([sys.executable, str(tmp_path / "scripts" / "preflight.py")], capture_output=True, text=True,
                       env={**os.environ, "PYTHONUTF8": "1"})
    assert r.returncode == 1 and "Traceback" not in r.stderr, r.stderr
    assert "folders are incomplete" in r.stderr and "Install the skill again" in r.stderr
