/* ios3ds 1.x kernel shim linker script */
/* SPDX-License-Identifier: GPL-3.0-or-later */

OUTPUT_ARCH(arm)
ENTRY(_shim1_base)
SECTIONS
{
    . = 0xC0840000;
    .text : { *(.text .text*) }
    .rodata : { *(.rodata*) }
    .data : { *(.data*) *(.bss* COMMON) }
    __shim1_end = .;
    ASSERT(__shim1_end <= 0xC0845F00, "shim1 code overlaps the probe snapshot area")

    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}
