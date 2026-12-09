# /financial-model

A Claude Code skill that builds a public company's financial model in Excel from its SEC filings, with one command.

```
/financial-model AAPL
```

You get `AAPL_model.xlsx` in a `Research/AAPL` folder on your Desktop:

- 10 years of quarterly and annual income statement, balance sheet and cash flow
- growth, margins, returns on capital, leverage, cash conversion and free cash flow under each line
- the company's GAAP to non-GAAP reconciliations, and its own operating metrics
- each statement is checked against every filing's own subtotals; the balance sheet balances, cash ties, and the
  quarters sum to the year
- non-GAAP and operating-metric numbers carry a note naming the document and line they came from; the
  operating-metric values are checked by code against that line

A number no filing prints (a derived fourth-quarter share count, a small rounding difference) is shown in orange,
with a note saying how it was made. A filing that does not add up to its own subtotals is named in the report,
never forced to fit.

## Install

You need [Claude Code](https://claude.com/claude-code), plus Node and Python (the skill tells you if either is
missing). Then one line, in a terminal (on Windows, in Git Bash):

```
git clone https://github.com/OWNER/financial-model ~/.claude/skills/financial-model
```

Start Claude Code and type `/financial-model` and a ticker. The first run installs one Python package and three
small Node packages, and asks for your name and email, which the SEC requires from automated tools; they are sent
only to sec.gov.

To update: `git -C ~/.claude/skills/financial-model pull`.

## What it covers

US-listed commercial and industrial companies that file 10-Ks. Not banks, insurers or REITs, and not foreign filers.
It reads 10-Ks, 10-Qs and earnings releases; a metric a company gives only in a slide deck or on a call is not picked up.

## What it is part of

This is the first step of a longer research process: forecasting, valuation, price history, street research and a
pitch, each as its own skill. If that is useful to you, get in touch.

MIT licence.
