"""The settings file is the only place a user's email, folders and keys live; defaults must work without one."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import pytest
import settings


@pytest.fixture(autouse=True)
def _no_onedrive(monkeypatch):
    for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):   # this machine's OneDrive must not leak in
        monkeypatch.delenv(v, raising=False)


def test_defaults_without_a_file(tmp_path, monkeypatch):
    monkeypatch.setenv("BUYSIDE_SETTINGS", str(tmp_path / "none.json"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))   # Windows' expanduser reads this, not HOME
    assert settings.research_dir() == str(tmp_path / "Desktop" / "Research")
    assert settings.load()["alpha_vantage_keys"] == []


def test_file_overrides_defaults_and_expands_home(tmp_path, monkeypatch):
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"research_dir": "~/Work/Research"}))
    monkeypatch.setenv("BUYSIDE_SETTINGS", str(f))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))   # Windows' expanduser reads this, not HOME
    assert settings.research_dir() == str(tmp_path / "Work" / "Research")


def test_xbrl_cli_default_and_file_override(tmp_path, monkeypatch):
    monkeypatch.setenv("BUYSIDE_SETTINGS", str(tmp_path / "none.json"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))   # Windows' expanduser reads this, not HOME
    assert settings.xbrl_cli() == str(tmp_path / "Desktop" / "edgar-xbrl-financials" / "bin" / "cli.js")
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"xbrl_cli": "~/tools/xbrl/bin/cli.js"}))
    monkeypatch.setenv("BUYSIDE_SETTINGS", str(f))
    assert settings.xbrl_cli() == str(tmp_path / "tools" / "xbrl" / "bin" / "cli.js")


def test_market_data_provider_defaults_to_free(tmp_path, monkeypatch):
    # a missing setting must mean the free sources, never a provider the user hasn't set up
    monkeypatch.setenv("BUYSIDE_SETTINGS", str(tmp_path / "none.json"))
    assert settings.load()["market_data_provider"] == "free"


# why: the default must point where each platform installs Chrome; a Mac bundle path on Windows fails every web-page PDF
def test_chrome_default_by_platform():
    assert settings.chrome_default("darwin").endswith("Google Chrome.app/Contents/MacOS/Google Chrome")
    env = {"ProgramFiles": r"C:\PF", "LOCALAPPDATA": r"C:\LA"}
    pf = os.path.join(r"C:\PF", "Google", "Chrome", "Application", "chrome.exe")
    la = os.path.join(r"C:\LA", "Google", "Chrome", "Application", "chrome.exe")
    assert settings.chrome_default("win32", env, lambda p: False) == pf       # none found: the usual place
    assert settings.chrome_default("win32", env, lambda p: p == la) == la     # the one that exists
    assert settings.chrome_default("linux", {}, lambda p: False).endswith(("google-chrome", "chromium"))


# why: Windows 11 often moves the Desktop into OneDrive and leaves no C:\Users\<you>\Desktop; the default research folder
# must land on the Desktop the user sees, not in a folder Windows never shows
def test_desktop_follows_onedrive_on_windows_only(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    home_desk, od_desk = str(tmp_path / "Desktop"), os.path.join(r"C:\OD", "Desktop")
    env = {"OneDrive": r"C:\OD"}
    assert settings.desktop("win32", env, lambda p: p == od_desk) == od_desk            # moved into OneDrive
    assert settings.desktop("win32", env, lambda p: True) == home_desk                 # a real ~/Desktop wins
    assert settings.desktop("win32", {}, lambda p: False) == home_desk                 # neither: the usual place
    assert settings.desktop("darwin", env, lambda p: p == od_desk) == home_desk        # never on a Mac
    got = settings.expand("~/Desktop/Research", "win32", env, lambda p: p == od_desk)
    assert got == os.path.normpath(os.path.join(od_desk, "Research"))
    assert settings.expand("~/DesktopX/R", "win32", env, lambda p: p == od_desk) == os.path.normpath(str(tmp_path / "DesktopX" / "R"))
