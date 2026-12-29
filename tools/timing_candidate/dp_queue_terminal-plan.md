# Terminal sync admission target

Keep opcode provenance separate. For one call to tick_rdp with
exactly one aligned word remaining, active DMA and command engine,
no freeze, bounded clean queue and age below 41, use the selected
XBUS or RDRAM byte as the first command. For either SyncPipe or
SyncFull, check full-queue backpressure and the divider transition
from zero to one. On the second eligible call, check the new depth
and marker, preservation of the older markers, CURRENT reaching END,
DMA clear and divider zero. MI.DP must be unchanged throughout.
All claims are individual symbolic transitions, with no controller,
guest horizon, ROM image, reset class, additional axiom or hardware
assumptions. The model schedule is UNPINNED.
