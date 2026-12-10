# /financial-model

A Claude Code skill that builds a public company's financial model in Excel from its SEC filings, with one command.

```
/financial-model AAPL
```

You get `AAPL_model.xlsx` in a `Research/AAPL` folder on your Desktop:

- 10 years of quarterly and annual income statement, balance sheet and cash flow
- growth, margins, returns on capital, leverage, cash conversion and free cash flow under each line
- the company's GAAP to non-GAAP reconciliations, and its own operating metrics (segments, regions, organic growth,
  subscribers, backlog, same-store sales... whatever the company reports)
- each statement is checked against every filing's own subtotals; the balance sheet balances, cash ties, and the
  quarters sum to the year
- non-GAAP and operating-metric numbers carry a note naming the document and line they came from, and code checks
  each one against that line

A number no filing prints (a derived fourth-quarter share count, a small rounding difference) is shown in orange,
with a note saying how it was made. A filing that does not add up to its own subtotals is named in the report,
never forced to fit. At the end, Claude lists every judgment call it made.

## Install

You need [Claude Code](https://claude.com/claude-code) on a Mac or Windows PC. The skill checks for Python and
Node on its first run and tells you how to install either if it is missing.

**The easy way:** in Claude Code, paste

```
Install the Claude Code skill from https://github.com/kghoff/financial-model into my skills folder
```

**Or in a terminal:**

Mac:
```
git clone https://github.com/kghoff/financial-model ~/.claude/skills/financial-model
```

Windows (PowerShell):
```
git clone https://github.com/kghoff/financial-model "$HOME\.claude\skills\financial-model"
```

Then start a new Claude Code session and type `/financial-model` and a ticker. The first run installs one Python
package and three small Node packages, and asks for your name and email, which the SEC requires from automated
tools; they are sent only to sec.gov. No accounts, keys or subscriptions.

## When a filing trips it

Companies lay out their filings in endless ways, and the skill has been tested on a few dozen of them, not all of
them. When a filing is laid out in a way the scripts misread, Claude fixes the script on your machine, checks the fix
against every layout already handled, and carries on. It asks your permission before changing a file, logs each fix
in `LOCAL_FIXES.md` in the skill's folder, and lists it in the final report. It never changes a number to make a
check pass.

## Updating

Ask Claude Code to "update the financial-model skill", or run
`git -C ~/.claude/skills/financial-model pull --autostash` (any fixes made on your machine are kept).

## What it covers

US-listed commercial and industrial companies that file 10-Ks. Not banks, insurers or REITs, and not foreign filers.
It reads 10-Ks, 10-Qs and earnings releases; a metric a company gives only in a slide deck or on a call is not
picked up. Open the model in Excel, where the formulas calculate.

## What it is part of

This is the first step of a longer research process: forecasting, valuation, price history, street research and a
pitch, each as its own skill. If that is useful to you, get in touch.

MIT licence.
