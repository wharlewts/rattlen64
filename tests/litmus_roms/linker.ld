/*
 * Linker script for rattlen64 C01-C10 VR4300i Silicon & Coherence Litmus ROM.
 *
 * Linked directly at canonical N64 post-IPL3 entry 0x80000400 (KSEG0).
 * Stack lives at 0x803FE000 (well clear of 0x8024D240 test line and 0xA03FF000
 * uncached LITM/v1 RDRAM mailbox).
 */
OUTPUT_ARCH(mips)
ENTRY(_start)

SECTIONS
{
    . = 0x80000400;

    .text : ALIGN(16) {
        *(.text.boot)
        *(.text .text.*)
    }

    .rodata : ALIGN(16) {
        *(.rodata .rodata.*)
    }

    .data : ALIGN(16) {
        *(.data .data.*)
    }

    . = ALIGN(16);
    _rom_payload_end = .;

    .bss (NOLOAD) : ALIGN(16) {
        _bss_start = .;
        *(.bss .bss.* COMMON)
        . = ALIGN(16);
        _bss_end = .;
    }

    /DISCARD/ : {
        *(.reginfo)
        *(.MIPS.abiflags)
        *(.comment)
        *(.note*)
        *(.eh_frame*)
    }
}
