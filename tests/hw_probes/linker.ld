/*
 * Linker script for rattlen64 freestanding hardware probe ROMs.
 *
 * Linked directly at canonical N64 post-IPL3 entry 0x80000400 (KSEG0).
 * Memory map (all within base 4 MiB RDRAM so probes run on 4 MiB and 8 MiB):
 *   0x8000_0000..0x8000_01FF  Installed VR4300i exception trampolines
 *   0x8000_0400..0x8000_F3FF  ROM payload (.text, .rodata, .data <= 60 KiB)
 *   0x8001_0000..0x800F_FFFF  .bss (N64P staging buffer, structs)
 *   0xA010_0000..0xA012_57FF  Uncached 320x240 RGBA16 VI framebuffer (150 KiB)
 *   0xA03F_D000..0xA03F_D0FF  Uncached COP2 memory/sentinel probe buffer
 *   0x803F_E000               Initial stack pointer (grows downward)
 *   0xA03F_E800..0xA03F_E83F  ExcDiag (16 words, cached alias for T12)
 *   0xA03F_FFF0..0xA03F_FFF7  Boot RAM size probe scratch (cleared after boot)
 */
OUTPUT_ARCH(mips)
ENTRY(_start)

/* Default diagnostic mapping. The timing probe supplies its own KSEG0
 * page for a warm exception path independent of uncached RDRAM traffic. */
PROVIDE(probe_excdiag_hi = 0xA03F);

SECTIONS
{
    . = 0x80000400;

    .text : ALIGN(16) {
        *(.text.boot)
        *(.text.probe_asm)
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
