"""User settings for the buyside skills: ~/.config/buyside-analyst/settings.json (BUYSIDE_SETTINGS overrides the path).

Command line: python3 settings.py research_dir  -> prints the expanded research folder.
(xbrl_cli: the edgar-xbrl-financials command line tool, used by model-industry.)
"""
import json
import os
import re
import shutil
import sys

if os.name == "nt" and not sys.flags.utf8_mode:   # the documents and the brain are UTF-8; Windows' default is cp1252
    raise SystemExit("Python must run in UTF-8 mode on Windows. Set the user environment variable PYTHONUTF8=1 once "
                     "(README, One-time setup), then open a new terminal.")


def chrome_default(platform=sys.platform, env=os.environ, exists=os.path.exists):
    """Google Chrome's executable where each platform installs it (the chrome_path setting overrides it)."""
    if platform == "darwin":
        return "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if platform == "win32":
        cands = [os.path.join(env[v], "Google", "Chrome", "Application", "chrome.exe")
                 for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if env.get(v)]
        return next((c for c in cands if exists(c)), cands[0] if cands else r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    return shutil.which("google-chrome") or shutil.which("chromium") or "google-chrome"


DEFAULTS = {"sec_contact": "", "research_dir": "~/Desktop/Research", "alpha_vantage_keys": [],
            "chrome_path": chrome_default(),
            "xbrl_cli": "~/Desktop/edgar-xbrl-financials/bin/cli.js",
            "market_data_provider": "free"}


def desktop(platform=sys.platform, env=os.environ, exists=os.path.isdir):
    """The user's Desktop. Windows often moves it into OneDrive (<OneDrive>\\Desktop) and leaves no ~/Desktop; the same
    rule as settings.mjs' desktopDir, so the Python and Node skills always agree on the research folder."""
    d = os.path.join(os.path.expanduser("~"), "Desktop")
    if platform == "win32" and not exists(d):
        for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
            if env.get(v) and exists(os.path.join(env[v], "Desktop")):
                return os.path.join(env[v], "Desktop")
    return d


def expand(p, platform=sys.platform, env=os.environ, exists=os.path.isdir):
    """~ expanded, with ~/Desktop as the real Desktop (desktop()); native separators."""
    m = re.match(r"~[/\\]Desktop(?=[/\\]|$)", p)
    if m:
        return os.path.normpath(desktop(platform, env, exists) + p[m.end():])
    return os.path.normpath(os.path.expanduser(p))


def path():
    return os.path.expanduser(os.environ.get("BUYSIDE_SETTINGS", "~/.config/buyside-analyst/settings.json"))


def load():
    p = path()
    data = {}
    if os.path.exists(p):
        with open(p) as f:
            data = json.load(f)
    return {**DEFAULTS, **data}


def xbrl_cli():
    return expand(load()["xbrl_cli"])


def research_dir():
    return expand(load()["research_dir"])


if __name__ == "__main__":
    print(research_dir() if sys.argv[1:] == ["research_dir"] else json.dumps(load(), indent=1))
