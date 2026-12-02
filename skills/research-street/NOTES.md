# research-street: why things are the way they are

## Peer documents, 2026-11-18
- The ABT run listed Dexcom's and Boston Scientific's Q3 calls as "blocked web pages" although DXCM's were on disk. Now
  agents request a competitor's call or filing in `doc_requests.txt`; step 2.3 fetches it with collect-documents'
  targeted fetch (local first) and resumes the agent.
- Peers live in each agent's `peer_docs.json`, read by `p2common.peer_items`, not in run.json: preflight rewrites
  run.json every run and would drop them.
- p2check lets an agent cite only the peer documents fetched for it, as readers may cite only their group's reports.
- Weighting: a peer's facts about its own business are facts (`official`, like a regulator); its claims about the
  market or the subject are an interested party's opinion (the ABT PM review, challenge R1); since 2026-11-28 (R-163)
  views of any source are weighed by reasoning, not tier, and tiers rank facts only.
- render.py can't tell a peer's call (`2026 Q3 DXCM call`) from a company document by its label, so step 8 passes the
  peer labels with `--outside-labels`.

## Street data: expectations by driver, 2026-12-02
- Vendor exports in `Sellside Research/_Street Data` (tier 6: the expectations bar, R-163) are read by code, not by
  the reader agents: `street_expect.py` (vendors.py and periods.py are copies of model-street's; keep in sync)
  writes `_work/expectations.md`, which the synthesis agent and the writers cite as `[Street data, L<n>]`. The
  readers still get the converted Markdown of those exports through the manifest and read them as documents.
- Why a code step: the numbers are exact and dated, and an agent retyping a 600-line tear sheet is where errors
  start. The number checker treats expectations.md as a source under the label "Street data", so every cited
  figure is checked against the file.
- Consensus first, one house second: a consensus export (Visible Alpha) is the Street; a vendor model (Canalyst) is
  its analysts' own estimate, so its lines appear only where the consensus has none (margins, mostly). The third
  table (ours vs the Street) needs /model-street's compare.json, so it is empty on a first pass and fills on reruns.
- The citation prints blue in the PDF (render.py colours own work and outside views by prefix; Street data is
  neither): left as is.

## Unfiled drops are filed by this skill (2026-12-02, the user)
Preflight used to stop on an unfiled PDF and send the user to /collect-documents. The user drops whole corpora
(broker PDFs, expert-call transcripts, vendor spreadsheets, screenshots) and asked that the street research file them
itself: preflight returns `unfiled` with the list, the skill follows collect-documents' steps 4 and 5 (the same
intake, so the filing is identical whichever skill runs it, as track-monitor already does weekly), reports what went
where, and reruns preflight. An unfiled file is never read as a source.

