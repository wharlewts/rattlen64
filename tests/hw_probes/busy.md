# Single guarded SI write reissue

**This is a one-shot study. Never include it in a campaign, normal
profile list, repeat block or automatic retry.** Only the silent image
exists. The separate [offline overlap fixture](overlap.md) uses a
different direction and must stay offline.

Question for one warm 8 MiB boot with no controller inputs and an idle
predecessor: after an SI write reports DMA_BUSY, does issuing the same
command once make SI_STATUS bit 3 observable, and does acknowledgement
leave it set? The [register review](../../docs/validation/github-si-dp.md)
distinguishes reference implementations that disagree. The
[SI and PIF description](https://www.neperos.com/article/q0a3zjce5eca1369)
and [Joybus format](https://n64brew.dev/wiki/Joybus_Protocol) motivate
the inert frame. This experiment overwrites volatile PIF RAM. There
are no PIF reads, controller requests or persistent commands.

## Offline preparation

From this directory run the following with private, authorized loader
inputs and fresh output paths. Neither command accesses hardware.

    python3 -B -m unittest -v test_busy
    python3 -B busy.py build "$REF" "$LICENSE" "$BUNDLE"

The single pinned next_busy-silent.z64 SHA-256 is
`3a2062110a41391f9f294eebe5dcd68ee3794834177afb72d215dfc815883a1a`.
The builder verifies both loader stages, the 6,444-byte linked payload,
the disassembly address/word pairs and all 693 hand-pinned kernel words.
The standard runner models a [cart write latch](../../crates/n64/src/mem.rt#L1018-L1027)
without writable ROM storage. There is no alternate image with a weaker
gate. The unit tests instead execute those same kernel words with a
synthetic warm flag, aligned mailbox, scripted SI statuses, delay slots
and a one-read PI latch. They cover writable and read-only backing
memory, partial stores and a second reset. This is bounded control-flow
testing at most 500,000 instructions per invocation. It excludes the
loader, C driver, cart timing and actual DMA behavior.

## One-shot boundary

Before staging require an idle, trusted predecessor, known controller
and accessory state, unique nonce with both halves nonzero, a cleared
mailbox, cleared output slots and the usual manifest and fresh capture
checks. The separate host interlock owns exclusive access. The 16-byte
mailbox at cart offset 0x03f00f80 holds big-endian words
`42555331 nonce_hi nonce_lo bdaaacce`. The nonce must match offset
0x03f00fc0. Never restore an arm after an attempted run.

The kernel requires warm entry and 8 MiB, verifies all four words and
the independent nonce, clears magic first, clears the remaining words,
discards one possible PI latch read and verifies all four zeros twice
between nonzero nonce reads. PI polling checks errors and stops after
16,384 polls per access. Any failure here returns without touching SI
or publishing a block. This preserves the first result across a spent
reset. Common boot then reaches its usual halt loop, leaving an external
reset available. Host verification of consumption and stale-arm cleanup
on staging or reset failure remain essential. A reset before the first
successful clear could leave a live arm. This depends on reliable cart
storage and exclusive host control.

## Transfer and interpretation

The kernel checks SI_STATUS masked by 0x100b and MI_INTR masked by 2.
Any entry bit set skips all transfers. Source physical 0x002b0100
contains FE followed by 63 zeros, including control byte 63. An
identical adjacent pad and guards 0x1357 and 0x2468 bound the scratch.
Both trials validate the entire region before and after use. Every
command writes 0x1fc007c0 to SI_WR64B at 0xa4800010. Address readback,
idle and interrupt checks must pass. Only after a successful serialized
control can the test issue its first command. The control accepts
only masked pairs (1, 1), (1, 0x1000) and (0x1000, 0x1000). After two
busy samples it requires uninterrupted 1s until 0x1000. Once complete,
the next sample must still show 0x1000 with MI.SI asserted. A reversed
sequence, a zero or a mixed state blocks the test. Exactly one extra store
is reachable, only on an immediate masked status of 1. Its acceptance
is unknown. DMA_BUSY might fall between the sample and store. There
is no retry. Polls have a 16,384-read bound per transfer and an
independent final drain of the same bound. Every armed exit writes
SI_STATUS and samples SI and MI. A timeout cannot guarantee idle.
A persistent error or wedged engine may require a power cycle.

Run the offline audit only with the private standard capture files
and separately verified host consumption.

    python3 -B busy.py audit "$BUNDLE" "$CAPTURE"

The audit checks the warm identity, source, image, cases, two matching
24 KiB windows, screen dimensions, CRC, echoed nonce and all 32 rows.
Only one final discovery block is expected. All values are in aux.
Unreached fields retain 0xdeadbeef.

| Case | Ordered fields |
|---|---|
| 2820 | Stage, entry SI and MI, initial post-ack SI and MI |
| 2821 and 2822 | Address, first SI, reissue flag, second SI, drained SI and MI, two guards, frame or pad changed, final address, post-ack SI and MI |
| 2823 | Busy bits at cleanup, final post-ack SI and MI |

Completion stage is 0x42555331. Stages 1 and 3 identify entry or
initial acknowledgement failure. For 10–19 (control) or 20–29 (test)
the last digit identifies source, idle, programmed address, control
status sequence, timeout, completion IRQ, guards, contents, final address
or acknowledgement respectively. Cleanup is checked separately.

The audit reports `reissue_observed` from case 2822 index 2 independently
of validity. True records the extra store, false records a skipped store
and null means no usable flag. An unreached record cannot establish
whether a command executed.

The predeclared persistent-error hypothesis predicts early control
samples 1 and 1, test samples 1 and 9, test completion 0x1008 and
both remaining SI samples 8. A clean control and observed reissue
with bit 3 clear can discriminate this prediction. A missing reissue
leaves overlap unresolved. The audit returns nonzero on any invalid
trial or differing word. Its unresolved count counts differing fields,
including poisoned fields. It cannot infer timing, command acceptance,
reset retention or repeatability from a single observation.

## Host checks

The [host interlock](busy_arm.py) expects the lab firmware v2.20.2
raw configuration mask of 4, consistent with the independent staging
audit. An enabled boolean is insufficient. After the previous idle
marker, clear and verify the mailbox before upload. In the reset hook
check the pinned image digest from busy.py, the exact case list, warm
manifest, full cart image, three empty output headers and read-back
nonce. Use a single persistent claim path outside the capture directory.
Record the claim before writing the arm and write the magic last.
Check for consumption before clearing anything on return. A missing
packet, timeout, failure to consume, or failed control spends the
attempt. Never retry. No generic runner should call this interlock.

    python3 -B -m unittest test_busy_arm
