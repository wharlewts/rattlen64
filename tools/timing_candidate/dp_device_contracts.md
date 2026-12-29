# Local proof obligations for the experimental DP queue

The [contract patch](dp_device_contracts.patch) adds six postconditions to
the [second device overlay](dp_device_boundaries.md). It changes no executable
statements. The queue timings remain **UNPINNED**.

| Function | Local guarantee under test | Directed faults |
|---|---|---|
| `sync_rdp_mirrors` | Preserve the RDP struct and the queue tuple | Toggle END bit 3, toggle queue age bit 0 |
| `queue_status` | Preserve both busy flags and the queue tuple | Invert the pipe flag, toggle the low queue bit |
| `rdp_write_mmio_n64` with pending START | Reset the divider, preserve depth, age and queued bits | Set divider to one |
| `rdp_write_mmio_n64` with duplicate END | Preserve the RDP struct and queue tuple | Toggle divider bit 0 |

The tuple consists of depth, age, queued SyncFull bits and transfer divider.
The last two statements require **nonzero queue depth and offset 4**.
Duplicate END also requires pipeline timing, no pending START, no freeze
and a written value whose aligned 24-bit address equals the prior END.
They exclude the empty queue at startup. The reset clause does not
specify the new address. The duplicate clause does not require all of
N64 to be unchanged. Updating bus and RSP mirrors is allowed.

These are single function transitions over model inputs. ROM, controller
and hardware reset domains are inapplicable. There is no guest horizon
or added axiom. In particular, the status helper guarantee concerns
the two activity flags. It does not specify raw counter behavior,
the full MMIO wrapper or the relation between the flags and hardware.
The [synthetic panel](dp_device_boundaries.md) checks examples separately.

The [recorded run](dp_device_contracts.json) passed the baseline and
rejected all six directed faults in their expected functions, with zero
unresolved cases in the development prover. Each edit was checked
separately on tree
`2b2ca02bfede8d99678e8c7ed63d594d877b57efe528cbe9d3575b64da2b92e5`.

## Replay

Use the exact unannotated second overlay from the boundary recipe in a
scratch tree. Copy the contract patch, Python driver and tests alongside
the device tools. Then run from the repository root.

```sh
p=tools/timing_candidate
git apply "$p/dp_device_contracts.patch"
python3 -B "$p/dp_device_contracts.py" --crates crates --logs "$PRIVATE_LOGS" \
  --workers 1 --jobs 4
(cd "$p" && python3 -B -m unittest test_dp_device_contracts)
```

The log directory must be new. The [driver](dp_device_contracts.py)
checks the console tree digest, builds seven target-free temporary
copies, and assigns each proof attempt a fresh cache. Each mutant
makes one implementation change. A refusal needs exit status 101, an
unproved goal in the expected function and the final N64 theorem
failure. A compiler error, wrong target, standalone tactic limit or
successful mutant rejects the report. Keep logs private. This driver
uses the development prover. Independent kernel replay is separate.
