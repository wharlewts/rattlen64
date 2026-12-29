# Time-separated IP2 repeats

The initial run showed variation near the boundary. To distinguish
isolated repeat drift from changes across a longer session, revisit
the same images about once an hour through the eight-hour window.
Start the first revisit around 08:30 UTC on 29 December 2026. Aim
for seven visits. Retain actual acquisition times and any missed
visits. No temperature or voltage measurement is available.

Use the original phase and placement controls (`next_phase` and
`next_cross`), straight-line discovery (`next_post`), then fixed-PC
validation (`next_sled`). Reverse the group order on even visits.
Alternate which build goes first per visit. Collect three pairs of
normal and silent runs per profile per visit. Each observation is
indexed by visit, profile, build, repeat, case and word. Retain all
differences from the original prediction. Never train on the validation
panel. Keep the frozen [conditional rule](ip2-post-predictions.md).

Use the same N64 with Expansion Pak, 8 MiB, warm `I_boot`, no controller
requests, IE disabled and the same checked discovery ROMs as the first
campaign. Preserve pre-upload source identity, image hashes, nonces,
reset metadata and two matching cart windows. Audit each block before
accepting it. Keep invalid captures and exclude them from the measurement
set. Supply a fresh nonce for any retry. A timeout or missing visit
remains unresolved. No proof axioms enter the comparison.

The testable prediction is that any new variation stays confined to
the previously observed transition region. List every newly variable
word separately. If a field outside the early Cause bit changes, stop
interpreting that row as a latency measurement. Report exact sets of
values and affected visits. A stable count of disagreements is insufficient
evidence for stable words. No probability or cause of drift follows from
this sampling schedule.
