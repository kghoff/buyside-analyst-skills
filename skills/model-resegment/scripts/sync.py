"""Keep the plans that name MOD rows in step with the re-segment, and record what was absorbed.

usage: python3 sync.py stage --plan <W>/resegment_plan.json --values <W>/kpi_values.json --out-dir <TMP>/sync
                             [--forecast-plan <model dir>/_model_work/forecast/forecast_plan.json]
                             [--kpi-plan <model dir>/_model_work/nongaap/kpi_plan.json]
       python3 sync.py record --work <W> --plan <W>/resegment_plan.json --values <W>/kpi_values.json --src <source folder>
                              [--quarter Q1 27 ...]
stage writes staged copies (forecast_plan.json: the old row keys renamed "<label> (old)"; kpi_plan.json and
kpi_values.json next to the kpi plan: new metrics appended once, old labels marked) into --out-dir and prints which;
the skill copies them back only together with the model. record appends to <W>/handled.json, which track-review's
resegment.py reads so a re-segment already carried into the model no longer stops a review."""
import argparse
import copy
import datetime as dt
import json
import os
import re
import sys

from plan_check import to_kpi_plan

DUP = re.compile(r"^(.*?)( #\d+)?$")


def old_name(key):
    """'SECTION | Label' -> 'SECTION | Label (old)'; a duplicate number stays last ('Label (old) #2')."""
    m = DUP.match(key)
    return f"{m.group(1)} (old){m.group(2) or ''}"


def rename_keys(obj, mapping):
    """Every string equal to an old key, and every template reference '{x:<old key>}', renamed. Returns (copy, count)."""
    n = [0]
    refs = {k: re.compile(r"(\{(?:[a-z0-9_]+:)?)" + re.escape(k) + r"\}") for k in mapping}   # methods.TOKEN

    def walk(o):
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v) for v in o]
        if isinstance(o, str):
            if o in mapping:
                n[0] += 1
                return mapping[o]
            for k, rx in refs.items():
                o, c = rx.subn(lambda m, k=k: m.group(1) + mapping[k] + "}", o)
                n[0] += c
        return o
    return walk(copy.deepcopy(obj)), n[0]


def append_kpi(kplan, kvals, plan, values):
    """model-kpis' plan and values with the new metrics appended (once) and the old rows' labels marked '(old)'."""
    kplan, kvals = copy.deepcopy(kplan), copy.deepcopy(kvals)
    old_labels = {o["key"].split(" | ", 1)[1].split(" #")[0] for o in plan.get("old_rows") or []}
    for m in kplan.get("metrics", []):
        if m.get("label") in old_labels:
            m["label"] += " (old)"
    have = {m.get("key") for m in kplan.get("metrics", [])}
    for m in to_kpi_plan(plan)["metrics"]:
        if m["key"] not in have:
            kplan.setdefault("metrics", []).append(m)
        if m["key"] in values:
            kvals[m["key"]] = values[m["key"]]
    return kplan, kvals


def cited_recasts(plan, values):
    """Stems of the Segment Recasts files the plan or the accepted values cite (a PDF and its _md twin share one)."""
    files = [c.get("file") for c in (plan.get("evidence") or []) + (plan.get("old_rows") or [])]
    files += [e.get("file") for v in values.values() for e in v.values() if isinstance(e, dict)]
    return sorted({os.path.splitext(os.path.basename(f))[0] for f in files
                   if f and f.replace("\\", "/").startswith("Segment Recasts/")})


def recast_files(src):
    """Stems of every file in <src>/Segment Recasts/ now: the reader was shown them all, so all are absorbed (an
    uncited second copy or spreadsheet must not stop every later review)."""
    d = os.path.join(src or "", "Segment Recasts")
    if not src or not os.path.isdir(d):
        return []
    return sorted({os.path.splitext(f)[0] for f in os.listdir(d)
                   if not f.startswith(".") and os.path.isfile(os.path.join(d, f))})


def record(work, entry):
    path = os.path.join(work, "handled.json")
    h = json.load(open(path)) if os.path.isfile(path) else []
    h.append(dict(entry, date=dt.date.today().isoformat()))
    json.dump(h, open(path, "w"), indent=1)
    return path


def _load(p):
    return json.load(open(p, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--plan", required=True)
    s.add_argument("--values", required=True)
    s.add_argument("--out-dir", required=True)
    s.add_argument("--forecast-plan")
    s.add_argument("--kpi-plan")
    r = sub.add_parser("record")
    r.add_argument("--work", required=True)
    r.add_argument("--plan", required=True)
    r.add_argument("--values", required=True)
    r.add_argument("--src")
    r.add_argument("--quarter", action="append", default=[])
    a = ap.parse_args()
    if a.cmd == "record":
        plan, values = _load(a.plan), _load(a.values)
        recasts = sorted(set(cited_recasts(plan, values)) | set(recast_files(a.src)))
        print(record(a.work, {"recasts": recasts, "quarters": a.quarter,
                              "effective": plan.get("effective")}))
        return 0
    plan, values = _load(a.plan), _load(a.values)
    os.makedirs(a.out_dir, exist_ok=True)
    report = {}
    if a.forecast_plan and os.path.isfile(a.forecast_plan):
        mapping = {o["key"]: old_name(o["key"]) for o in plan.get("old_rows") or []}
        fp, n = rename_keys(_load(a.forecast_plan), mapping)
        json.dump(fp, open(os.path.join(a.out_dir, "forecast_plan.json"), "w"), indent=1)
        report["forecast_plan"] = {"renamed": n}
    if a.kpi_plan and os.path.isfile(a.kpi_plan):
        kv = os.path.join(os.path.dirname(a.kpi_plan), "kpi_values.json")
        kp, kvals = append_kpi(_load(a.kpi_plan), _load(kv) if os.path.isfile(kv) else {}, plan, values)
        json.dump(kp, open(os.path.join(a.out_dir, "kpi_plan.json"), "w"), indent=1)
        json.dump(kvals, open(os.path.join(a.out_dir, "kpi_values.json"), "w"), indent=1)
        report["kpi_plan"] = {"metrics": len(kp.get("metrics", []))}
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
