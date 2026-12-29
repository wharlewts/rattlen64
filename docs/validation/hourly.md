# Warm IP2 observations across four hours

Protocol frozen before the first visit on December 29, 2026. Use the
[post-cycle qualification](architecture.md#after-the-power-cycle) and
[original predictions](architecture-freeze.json) without refitting.
This is a new series, separate from both earlier series. All timing
remains UNPINNED. A repeated discrepancy keeps dependent claims open.

Start visits at 16:25, 17:25, 18:25 and 19:25 UTC. At visits 1 and 3
run phase, cross, post, sled in that order with normal logging first.
At visits 2 and 4 reverse panel order and start silent. Alternate
logging modes three times per panel. Both factors change together,
so this design cannot isolate either effect. Retain each leg separately.
Mark interrupted visits incomplete and keep invalid attempts out of
the measurement counts. Record other experiments between visits.

Use the same eight SHA-256 identities as [before](architecture-restart.json),
one 8 MiB console with Expansion Pak, warm I_boot, no controller requests,
one finite panel per reset and no proof axioms. Require the physical
pair gates, independent manifest and nonce checks and unchanged control
fields. Report unresolved immediate-model words per run. Count frozen
rule errors separately by panel and gap. Check if phase fields 1345.6
and 1345.7 retain the restart values 0x201 and 0x601. Check both SP
directions at gaps 18 and 19 and flag any errors outside those gaps.
Preserve all exceptions even when a majority agrees. These correlated
observations cannot establish a clock constant, a drift mechanism or
cold behavior. The [within-reset test](../../tests/hw_probes/repeat_ip2.md)
has a separate schedule and scoring protocol.
