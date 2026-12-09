"""/financial-model builds even when a filing does not tie or cannot be read, and must tell the user exactly which
periods those are. The only place that knows is extract.py's main loop; before this it said so only in a Markdown
table, which no code can act on."""
import json, os, subprocess, sys

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")


def test_a_filing_with_no_statements_is_recorded_as_unread(tmp_path):
    md = tmp_path / "src" / "10-Ks" / "_md"
    md.mkdir(parents=True)
    (md / "TEST 2025 10-K.md").write_text("# Annual report\n\nNo statements here.\n", encoding="utf-8")
    work = tmp_path / "work"
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "extract.py"), "--src", str(tmp_path / "src"), "--work", str(work)],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stdout + r.stderr          # a failure is still a failure for /model-historicals
    P = json.load(open(work / "periods.json"))
    assert list(P["unread"]) == ["FY 25"] and "could not find statements" in P["unread"]["FY 25"][0]
    assert P["untied"] == {} and "FY 25" not in P["periods"]


# The smallest 10-K extract.py reads in full: three statements of 13+ rows (mdtables.find_tables wants more than 12).
# Every subtotal ties except total assets, which the filing prints 50 above the sum of its lines.
UNTIED_10K = """# Annual report

CONSOLIDATED STATEMENTS OF OPERATIONS

(in millions, except per share data)

| | 2025 |
|---|---|
| Revenue | 1,000.0 |
| Cost of sales | 600.0 |
| Gross profit | 400.0 |
| Operating expenses: | |
| Research and development | 100.0 |
| Selling, general and administrative | 150.0 |
| Total operating expenses | 250.0 |
| Operating income | 150.0 |
| Interest expense | 10.0 |
| Income before income taxes | 140.0 |
| Provision for income taxes | 30.0 |
| Net income | 110.0 |
| Basic net income per share | 1.10 |
| Diluted net income per share | 1.00 |
| Weighted average shares used in computing basic net income per share | 100.0 |
| Weighted average shares used in computing diluted net income per share | 110.0 |

CONSOLIDATED BALANCE SHEETS

(in millions)

| | 2025 |
|---|---|
| Assets | |
| Current assets: | |
| Cash and cash equivalents | 200.0 |
| Accounts receivable, net | 100.0 |
| Inventory | 50.0 |
| Total current assets | 350.0 |
| Property and equipment, net | 300.0 |
| Goodwill | 100.0 |
| Total assets | 800.0 |
| Liabilities and stockholders' equity | |
| Current liabilities: | |
| Accounts payable | 80.0 |
| Accrued liabilities | 70.0 |
| Total current liabilities | 150.0 |
| Long-term debt | 250.0 |
| Total liabilities | 400.0 |
| Stockholders' equity: | |
| Common stock | 100.0 |
| Retained earnings | 300.0 |
| Total stockholders' equity | 400.0 |
| Total liabilities and stockholders' equity | 800.0 |

CONSOLIDATED STATEMENTS OF CASH FLOWS

(in millions)

| | 2025 |
|---|---|
| Operating activities: | |
| Net income | 110.0 |
| Depreciation and amortization | 40.0 |
| Stock-based compensation | 20.0 |
| Accounts receivable | (10.0) |
| Net cash provided by operating activities | 160.0 |
| Investing activities: | |
| Purchases of property and equipment | (60.0) |
| Net cash used in investing activities | (60.0) |
| Financing activities: | |
| Repayment of long-term debt | (50.0) |
| Net cash used in financing activities | (50.0) |
| Net increase in cash and cash equivalents | 50.0 |
| Cash and cash equivalents at beginning of period | 150.0 |
| Cash and cash equivalents at end of period | 200.0 |
"""


def test_a_filing_that_reads_but_does_not_tie_is_recorded_as_untied_and_still_built(tmp_path):
    # /financial-model builds this year from the filing's printed numbers and lists it as not verified
    # (verify.py --allow-untied, plan_build.py). Both read "untied"; without it the year would fail with no reason
    # the report can give, or be dropped although its statements were read.
    md = tmp_path / "src" / "10-Ks" / "_md"
    md.mkdir(parents=True)
    (md / "TEST 2025 10-K.md").write_text(UNTIED_10K, encoding="utf-8")
    work = tmp_path / "work"
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "extract.py"), "--src", str(tmp_path / "src"), "--work", str(work)],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stdout + r.stderr          # /model-historicals still stops on it
    P = json.load(open(work / "periods.json"))
    assert list(P["untied"]) == ["FY 25"], r.stdout + r.stderr
    assert P["untied"]["FY 25"] == ["total assets 750.0 vs 800.0"]      # the reason names the subtotal and both numbers
    assert "FY 25" in P["periods"] and P["unread"] == {}                 # read and kept, so the year can be built


from verify import split_flagged


def test_failures_in_an_untied_filings_year_are_flagged_not_failed():
    fails = ["Q2 22 total assets: model 10 vs filing 12", "Q4 22 net income vs Q4 release: model 3 vs filing 4",
             "FY 22 REV Q1-Q4 sum: model 9 vs filing 10", "Q1 23 revenue: model 5 vs filing 6"]
    real, flagged = split_flagged(fails, {"Q2 22": ["liabilities + equity != assets"]})
    assert real == ["Q1 23 revenue: model 5 vs filing 6"]      # another year's failure is a real failure, never hidden
    assert len(flagged) == 3


def test_nothing_is_flagged_when_every_filing_tied():
    # also the /model-historicals path: without --allow-untied, verify.py's main passes {} here whatever periods.json
    # holds, so every failed check stays a failure and the skill still stops on it
    fails = ["Q1 23 revenue: model 5 vs filing 6"]
    assert split_flagged(fails, {}) == (fails, [])
