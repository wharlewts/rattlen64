/* Same three instructions at 80000e54..80000e5c for all fill pairs.
 * Timing UNPINNED. https://n64brew.dev/wiki/VR4300#Cache
 */
.set noreorder
.set noat
.set nomacro
.text
    lui   $t3, 0x8000
    cache 0x14, FIRST($t3)
    cache 0x14, SECOND($t3)
    nop
