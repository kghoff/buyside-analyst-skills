"""First-run check for /financial-model.

usage: python3 preflight.py [--python "<the python command in use>"]     prints {"ok": bool, "problems": [{what, why, fix}]}
       python3 preflight.py --set-contact "Jane Doe jane@fund.com"       saves the SEC contact in the settings file

It reports and fixes nothing itself: each problem carries the exact command, which the skill runs with the user's
permission. The folders differ between this repo (skills/financial-model/) and the giveaway (the skill at the root,
the four skills under steps/), so both are looked for."""
import argparse, importlib.util, json, os, re, subprocess, sys

BASE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
LIB = next((p for p in (os.path.join(BASE, "lib"), os.path.join(BASE, "..", "..", "lib"))
            if os.path.isfile(os.path.join(p, "settings.py"))), None)
COLLECT = next((p for p in (os.path.join(BASE, "steps", "collect-documents"), os.path.join(BASE, "..", "collect-documents"))
                if os.path.isdir(p)), None)


def node_fix(platform):
    if platform == "win32":
        return "In PowerShell: winget install OpenJS.NodeJS.LTS  (then open a new terminal and run the skill again)"
    return "brew install node, or the installer at https://nodejs.org  (then run the skill again)"


def read_settings(path):
    """-> (settings, error). No file is no error; a file that cannot be read as a JSON object is, and gives {}."""
    if not os.path.exists(path):
        return {}, None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return {}, str(e)
    return (data, None) if isinstance(data, dict) else ({}, "it does not hold a JSON object")


def settings_fix(path, error):
    return (f'the settings file "{path.replace(os.sep, "/")}" cannot be read ({error}): correct it, or delete it '
            "(deleting it resets every setting), then run the skill again")


def problems(platform, collect_dir, python, openpyxl, node_modules, node_major, contact, settings_error=None):
    """settings_error: (path, error) when the settings file could not be read; the contact is then unknown, not absent."""
    out = []
    if not openpyxl:
        out.append({"what": "openpyxl", "why": "the Python package that writes the Excel model is not installed",
                    "fix": f"{python} -m pip install openpyxl"})
    if not node_modules:
        out.append({"what": "node packages", "why": "the three small packages that turn SEC filings into text are not installed",
                    "fix": f'npm install --omit=dev --prefix "{collect_dir}"'})
    if node_major is None or node_major < 18:
        out.append({"what": "node", "why": f"Node 18 or later is needed (found {node_major or 'none'})", "fix": node_fix(platform)})
    c = (contact or "").strip()
    if settings_error:
        out.append({"what": "settings file", "why": "the settings file is not valid JSON, so the SEC contact in it cannot be read",
                    "fix": settings_fix(*settings_error)})
    elif not c or re.search("github", c, re.I):
        out.append({"what": "sec contact",
                    "why": "the SEC asks automated clients to say who they are, and blocks any contact that mentions github" if c
                           else "the SEC asks automated clients to say who they are (a name and an email)",
                    "fix": 'ask the user for their name and email, then: preflight.py --set-contact "<name> <email>"'})
    return out


def set_contact(path, contact):
    data, bad = read_settings(path)
    if bad:                                # never overwrite a file that could not be read: its other settings would be lost
        raise SystemExit("Nothing was saved: " + settings_fix(path, bad) + ".")
    data["sec_contact"] = contact.strip()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def node_major():
    try:
        v = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()
        return int(v.lstrip("v").split(".")[0])
    except (OSError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--python", default="python3"); ap.add_argument("--set-contact")
    a = ap.parse_args()
    if LIB is None or COLLECT is None:
        raise SystemExit("This skill's folders are incomplete (the settings reader or the document collector is missing). "
                         "Install the skill again.")
    sys.path.insert(0, LIB)
    import settings
    if a.set_contact:
        if re.search("github", a.set_contact, re.I):
            raise SystemExit('The contact must not contain "github": the SEC silently blocks such requests.')
        set_contact(settings.path(), a.set_contact)
        print(f"saved in {settings.path()}".replace(os.sep, "/"))
        return
    data, bad = read_settings(settings.path())
    found = problems(sys.platform, COLLECT.replace(os.sep, "/"), a.python,
                     openpyxl=importlib.util.find_spec("openpyxl") is not None,
                     node_modules=os.path.isdir(os.path.join(COLLECT, "node_modules", "cheerio")),
                     node_major=node_major(), contact=data.get("sec_contact", ""),
                     settings_error=(settings.path(), bad) if bad else None)
    print(json.dumps({"ok": not found, "problems": found}, indent=1))


if __name__ == "__main__":
    main()
