OUTPUT_ARCH(mips)
ENTRY(_start)
SECTIONS {
  .boot 0x80000400 : { *(.text.boot) *(.copyboot) }
  _source = ALIGN(ADDR(.boot) + SIZEOF(.boot), 16);
  .resident 0x80700000 : AT(_source) {
    _begin = .;
    *(.resident)
    . = ALIGN(16);
    _end = .;
  }
  _length = SIZEOF(.resident);
  ASSERT(_length < 0x8000, "resident too large")
  _bss_start = 0x80010000;
  _bss_end = _bss_start;
  /DISCARD/ : { *(.reginfo .MIPS.abiflags .comment .note* .eh_frame*) }
}
