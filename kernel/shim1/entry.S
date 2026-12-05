@ ios3ds 1.x kernel shim: ARMv6 code for trap-and-emulate of S5L8900 MMIO.
@ Linked at VA 0xC0840000 (PA 0x20840000, same physical as 4.x shim).
@ The iPhone OS 1.x kernel uses virtBase = 0xC0000000 with a linear map
@ VA = PA + 0xA0000000. This shim replaces the data-abort vector and
@ emulates every S5L8900 MMIO access that faults.
@
@ Data-abort flow:
@   1. Kernel executes LDR/STR to S5L8900 register (e.g. 0x18000000+)
@   2. MMU fault -> data-abort vector -> shim1_dabt_entry
@   3. Decode faulting instruction (ARM/Thumb, shifted offset, LDRH/STRH, etc.)
@   4. Walk TTBR0 to recover physical address
@   5. Match against S5L8900 register map
@   6. Model device (timer, VIC, UART, CLCD, GPIO, etc.) or shadow write
@   7. Resume after the faulting instruction
@
@ SPDX-License-Identifier: GPL-3.0-or-later

#include "shim1.h"

    .arch armv6k
    .arm
    .section .text, "ax"

    .equ SHIM_PANIC_REQ,  0x6500
    .equ SHIM_SIZE,       0x10000
    .equ RING_SIZE_OFF,   4
    .equ RING_HEAD_OFF,   8
    .equ RING_BUF_OFF,    16

    .equ PHYS_BASE,       0x20000000
    .equ VIRT_BASE,       IOS3DS_SHIM1_VIRT_BASE
    .equ LINEAR_OFFSET,   0xA0000000      @ VA = PA + 0xA0000000 for 1.x
    .equ PRIV_PA,         0x17E00000      @ MPCore private region (SCU/GIC/timers)
    .equ PRIV_VA,         (PRIV_PA + LINEAR_OFFSET)
    .equ PRIV_SECTION,    (PRIV_PA | (1 << 10) | (1 << 4) | (1 << 2) | 2)

    .equ GICC_CTRL,   0x100
    .equ GICC_PMR,    0x104
    .equ GICC_IAR,    0x10C
    .equ GICC_EOIR,   0x110
    .equ GICD_CTRL,   0x1000
    .equ GICD_ISENABLER0, 0x1100
    .equ GICD_IPRIORITY,  0x1400
    .equ PT_LOAD,     0x600
    .equ PT_COUNT,    0x604
    .equ PT_CTRL,     0x608
    .equ PT_ISR,      0x60C
    .equ WD_LOAD,     0x620
    .equ WD_COUNT,    0x624
    .equ WD_CTRL,     0x628
    .equ WD_DISABLE,  0x634

    .equ PRESCALE,    127
    .equ PT_CTRL_RUN, ((PRESCALE << 8) | 4 | 1)
    .equ WD_CTRL_RUN, ((PRESCALE << 8) | 2 | 1)
    .equ IRQ_PTIMER,  29
    .equ IRQ_PDC0,    42
    .equ AXI_PA,      0x1FF00000
    .equ AXI_VA,      (AXI_PA + LINEAR_OFFSET)

    .equ KERNEL_DABT_CONT, IOS3DS_KPI_KERNEL_DABT_CONT

    .global _shim1_base
_shim1_base:
    b shim1_putc                    @ +0x00
    .word 0x314D4853                @ +0x04 'SHM1'
    .word 1                         @ +0x08 version
    .word 0                         @ +0x0C reserved
    b shim1_get_abstime             @ +0x10
    b shim1_get_decrementer         @ +0x14
    b shim1_set_decrementer         @ +0x18
    b shim1_irq                     @ +0x1C
    b shim1_mdevstrategy            @ +0x20
    b shim1_iic_transfer            @ +0x24
    b shim1_dabt_entry              @ +0x28  DATA-ABORT ENTRY (trap-and-emulate)

@ ---------------------------------------------------------------------------
@ Statistics / state (read by ARM9 via physical address = shim_pa + off)
    .balign 32
st1_inited:       .word 0           @ +0x40
st1_ticks_hi:     .word 0           @ +0x44
st1_last_up:      .word 0           @ +0x48
st1_timer_irqs:   .word 0           @ +0x4C
st1_other_irqs:   .word 0           @ +0x50
st1_last_irq:     .word 0           @ +0x54
st1_dabt_count:   .word 0           @ +0x58  total data aborts handled
st1_l1_old:       .word 0           @ +0x5C
dabt_save0:       .word 0           @ +0x60  faulting instruction
dabt_save1:       .word 0           @ +0x64  fault address (FAR)
dabt_save2:       .word 0           @ +0x68  FSR
st1_panic_req:    .word 0           @ +0x6C
cfg1_vic0_pa:     .word 0           @ +0x70
cfg1_clcd_pa:     .word 0           @ +0x74
st1_vblanks:      .word 0           @ +0x78
st1_injected:     .word 0           @ +0x7C

@ Per-device abort counts (for profiling)
st1_dabt_timer:   .word 0           @ +0x80
st1_dabt_vic:     .word 0           @ +0x84
st1_dabt_uart:    .word 0           @ +0x88
st1_dabt_gpio:    .word 0           @ +0x8C
st1_dabt_clcd:    .word 0           @ +0x90
st1_dabt_power:   .word 0           @ +0x94
st1_dabt_clkrst:  .word 0           @ +0x98
st1_dabt_nand:    .word 0           @ +0x9C
st1_dabt_otg:     .word 0           @ +0xA0
st1_dabt_touch:   .word 0           @ +0xA4
st1_dabt_accel:   .word 0           @ +0xA8
st1_dabt_other:   .word 0           @ +0xAC

@ ---------------------------------------------------------------------------
@ void shim1_putc(int c): append to the log ring
shim1_putc:
    adr r1, _shim1_base
    add r1, r1, #SHIM_SIZE
    ldr r2, [r1, #RING_HEAD_OFF]
    ldr r3, [r1, #RING_SIZE_OFF]
    cmp r3, #0
    bxeq lr
    sub r3, r3, #1
    and r3, r2, r3
    add r3, r3, r1
    add r3, r3, #RING_BUF_OFF
    strb r0, [r3]
    bic r3, r3, #31
    mcr p15, 0, r3, c7, c10, 1
    add r2, r2, #1
    str r2, [r1, #RING_HEAD_OFF]
    add r3, r1, #RING_HEAD_OFF
    bic r3, r3, #31
    mcr p15, 0, r3, c7, c10, 1
    mov r3, #0
    mcr p15, 0, r3, c7, c10, 4
    bx lr

@ ---------------------------------------------------------------------------
@ shim1_init: map MPCore private region, start watchdog, enable GIC
shim1_init:
    ldr r0, st1_inited
    cmp r0, #0
    bxne lr
    mrs r12, cpsr
    cpsid if

    @ L1 table walk to install PRIV_VA section
    mrc p15, 0, r0, c2, c0, 1
    bic r0, r0, #0xFF
    bic r0, r0, #0x3F00
    sub r0, r0, #PHYS_BASE
    add r0, r0, #VIRT_BASE
    ldr r1, =((PRIV_VA >> 20) << 2)
    add r0, r0, r1
    ldr r1, [r0]
    str r1, st1_l1_old
    ldr r1, =PRIV_SECTION
    str r1, [r0]
    mcr p15, 0, r0, c7, c10, 1
    mov r1, #0
    mcr p15, 0, r1, c7, c10, 4
    mcr p15, 0, r1, c7, c5, 4
    ldr r0, =PRIV_VA
    mcr p15, 0, r0, c8, c7, 1
    mcr p15, 0, r1, c7, c10, 4
    mcr p15, 0, r1, c7, c5, 4

    @ AXI WRAM section for fake register pages
    mrc p15, 0, r2, c2, c0, 1
    bic r2, r2, #0xFF
    bic r2, r2, #0x3F00
    sub r2, r2, #PHYS_BASE
    add r2, r2, #VIRT_BASE
    ldr r1, =((AXI_VA >> 20) << 2)
    add r1, r1, r2
    ldr r0, =(AXI_PA | (1 << 10) | (1 << 4) | (1 << 2) | 2)
    str r0, [r1]
    mcr p15, 0, r1, c7, c10, 1
    mov r1, #0
    mcr p15, 0, r1, c7, c10, 4
    mcr p15, 0, r1, c7, c5, 4
    ldr r0, =AXI_VA
    mcr p15, 0, r0, c8, c7, 1
    mcr p15, 0, r1, c7, c10, 4
    mcr p15, 0, r1, c7, c5, 4

    @ Watchdog -> timer mode, free running
    ldr r1, =0x12345678
    str r1, [r0, #WD_DISABLE]
    ldr r1, =0x87654321
    str r1, [r0, #WD_DISABLE]
    mvn r1, #0
    str r1, [r0, #WD_LOAD]
    ldr r1, =WD_CTRL_RUN
    str r1, [r0, #WD_CTRL]

    @ Private timer stopped, status clear
    mov r1, #0
    str r1, [r0, #PT_CTRL]
    mov r1, #1
    str r1, [r0, #PT_ISR]

    @ GIC: priority 0 for IRQ 29, enable it, enable distributor + CPU interface
    add r2, r0, #GICD_CTRL
    mvn r1, #0
    str r1, [r2, #0x180]    @ ICENABLER0..7
    str r1, [r2, #0x184]
    str r1, [r2, #0x188]
    str r1, [r2, #0x18C]
    str r1, [r2, #0x190]
    str r1, [r2, #0x194]
    str r1, [r2, #0x198]
    str r1, [r2, #0x19C]
    str r1, [r2, #0x280]    @ ICPENDR0..7
    str r1, [r2, #0x284]
    str r1, [r2, #0x288]
    str r1, [r2, #0x28C]
    str r1, [r2, #0x290]
    str r1, [r2, #0x294]
    str r1, [r2, #0x298]
    str r1, [r2, #0x29C]
    mov r1, #0
    strb r1, [r2, #(GICD_IPRIORITY - GICD_CTRL + IRQ_PTIMER)]
    mov r1, #(1 << IRQ_PTIMER)
    str r1, [r2, #(GICD_ISENABLER0 - GICD_CTRL)]
    ldr r1, [r2]
    orr r1, r1, #1
    str r1, [r2]
    mov r1, #0xF0
    str r1, [r0, #GICC_PMR]
    mov r1, #1
    str r1, [r0, #GICC_CTRL]

    mov r1, #1
    str r1, st1_inited
    msr cpsr_c, r12
    bx lr

@ ---------------------------------------------------------------------------
@ u64 shim1_get_abstime(cpu_data *r3): 64-bit timebase from watchdog
shim1_get_abstime:
    ldr r2, st1_inited
    cmp r2, #0
    bne 1f
    mrs r12, cpsr
    cpsid if
    bl shim1_init
    msr cpsr_c, r12
1:
    mrs r12, cpsr
    cpsid if
    ldr r2, =PRIV_VA
    ldr r0, [r2, #WD_COUNT]
    mvn r0, r0              @ count up
    ldr r2, st1_last_up
    ldr r1, st1_ticks_hi
    cmp r0, r2
    addlo r1, r1, #1
    strlo r1, st1_ticks_hi
    str r0, st1_last_up
    ldr r2, st1_dabt_count
    add r2, r2, #1
    str r2, st1_dabt_count
    msr cpsr_c, r12
    ldr r2, [r3, #0x50]
    adds r0, r0, r2
    ldr r2, [r3, #0x54]
    adc r1, r1, r2
    bx lr

@ u32 shim1_get_decrementer(cpu_data *r3)
shim1_get_decrementer:
    ldr r2, st1_inited
    cmp r2, #0
    moveq r0, #0
    bxeq lr
    ldr r2, =PRIV_VA
    ldr r0, [r2, #PT_COUNT]
    bx lr

@ void shim1_set_decrementer(u32 ticks, cpu_data *r3)
shim1_set_decrementer:
    push {r0, r1, r3, lr}
    ldr r0, =(_shim1_base + SHIM_PANIC_REQ)
    mov r1, #4
    bl shim1_l2_inv_kva
    ldr r2, =(_shim1_base + SHIM_PANIC_REQ)
    mcr p15, 0, r2, c7, c6, 1
    ldr r2, [r2]
    pop {r0, r1, r3, lr}
    cmp r2, #0
    bne shim1_user_panic
    push {r3, lr}
    bl shim1_init
    pop {r3, lr}
    str r0, [r3, #0x60]
    ldr r2, =PRIV_VA
    mov r1, #0
    str r1, [r2, #PT_CTRL]
    mov r1, #1
    str r1, [r2, #PT_ISR]
    str r0, [r2, #PT_LOAD]
    ldr r1, =PT_CTRL_RUN
    str r1, [r2, #PT_CTRL]
    bx lr

@ ---------------------------------------------------------------------------
@ Data-abort entry: the core of trap-and-emulate
@ r0-r3, r12, lr, spsr available (abort mode)
@ FAR = fault address, FSR = fault status
@ We must decode the faulting instruction, emulate it, and resume.
shim1_dabt_entry:
    @ Save abort-mode registers
    mrc p15, 0, r1, c6, c0, 0     @ FAR (fault address)
    mrc p15, 0, r2, c5, c0, 0     @ FSR (fault status)
    str r0, dabt_save0            @ faulting instruction (from LR_abt - 8/4)
    str r1, dabt_save1            @ FAR
    str r2, dabt_save2            @ FSR

    @ Increment total abort counter
    ldr r3, st1_dabt_count
    add r3, r3, #1
    str r3, st1_dabt_count

    @ Determine faulting instruction address
    @ LR_abt = address of faulting instruction + 8 (ARM) or +4 (Thumb)
    mrs r3, spsr
    tst r3, #0x20                 @ T bit (Thumb state)
    bne shim1_dabt_thumb
    @ ARM state: LR_abt - 8
    sub r3, lr, #8
    b shim1_dabt_decode_arm

shim1_dabt_thumb:
    @ Thumb state: LR_abt - 4
    sub r3, lr, #4
    @ Thumb decoding not yet implemented - fall through to shadow
    b shim1_dabt_shadow_write

shim1_dabt_decode_arm:
    @ r3 = faulting instruction address
    ldr r0, [r3]                  @ load instruction
    str r0, dabt_save0            @ save for debug

    @ Check condition codes (bits 31:28)
    mov r1, r0, lsr #28
    cmp r1, #0xF                  @ NV (never) - skip
    beq shim1_dabt_resume_next
    @ TODO: evaluate other conditions - for now assume always executed

    @ Check for load/store immediate offset (bits 27:25 = 0b010/011)
    mov r1, r0, lsr #25
    and r1, r1, #7
    cmp r1, #2                    @ 010 = LDR/STR immediate
    beq shim1_dabt_ldr_str_imm
    cmp r1, #3                    @ 011 = LDR/STR register
    beq shim1_dabt_ldr_str_reg
    cmp r1, #4                    @ 100 = LDR/STR halfword/byte immediate
    beq shim1_dabt_ldr_str_hb_imm
    cmp r1, #6                    @ 110 = LDRD/STRD
    beq shim1_dabt_ldrd_strd

    @ Not a recognized load/store - shadow write and resume
    b shim1_dabt_shadow_write

@ ---------------------------------------------------------------------------
@ LDR/STR immediate offset (bits 27:25 = 010)
@ Bits: [31:28]=cond, [27:25]=010, [24]=I(0), [23]=U, [22]=B, [21]=W, [20]=L,
@       [19:16]=Rn, [15:12]=Rd, [11:0]=offset12
shim1_dabt_ldr_str_imm:
    @ Extract Rn (base register)
    mov r1, r0, lsr #16
    and r1, r1, #0xF
    @ Extract Rd (dest/source register)
    mov r2, r0, lsr #12
    and r2, r2, #0xF
    @ Extract U (bit 23), B (bit 22), W (bit 21), L (bit 20)
    mov r4, r0, lsr #20
    and r4, r4, #0xF
    @ U = bit 3 of r4, B = bit 2, W = bit 1, L = bit 0
    @ Extract offset12
    and r5, r0, #0xFFF

    @ Get base register value from saved user registers
    @ We need to find where the kernel saved r0-r13
    @ For now, assume we can't easily access them - shadow write
    b shim1_dabt_shadow_write

@ ---------------------------------------------------------------------------
@ LDR/STR register offset (bits 27:25 = 011)
@ Bits: [31:28]=cond, [27:25]=011, [24]=0, [11:7]=shift, [6:4]=0, [3:0]=Rm
shim1_dabt_ldr_str_reg:
    b shim1_dabt_shadow_write

@ ---------------------------------------------------------------------------
@ LDRH/STRH/LDRSB/LDRSH immediate (bits 27:25 = 100)
shim1_dabt_ldr_str_hb_imm:
    b shim1_dabt_shadow_write

@ ---------------------------------------------------------------------------
@ LDRD/STRD (bits 27:25 = 110)
shim1_dabt_ldrd_strd:
    b shim1_dabt_shadow_write

@ ---------------------------------------------------------------------------
@ Shadow write: for unhandled accesses, write to fake page and resume
shim1_dabt_shadow_write:
    @ r1 = FAR (fault address)
    ldr r1, dabt_save1
    @ Check if it's in S5L8900 register space (0x18000000 - 0x180FFFFF)
    ldr r2, =0x18000000
    cmp r1, r2
    blo shim1_dabt_resume_next
    ldr r2, =0x18100000
    cmp r1, r2
    bhs shim1_dabt_resume_next

    @ Map to fake page: fake_pa = FAKEIO_BASE + (FAR - 0x18000000)
    sub r2, r1, #0x18000000
    ldr r3, =FAKEIO_BASE
    add r2, r2, r3

    @ Get instruction to determine load vs store
    ldr r3, dabt_save0
    mov r4, r3, lsr #20
    and r4, r4, #1              @ L bit (bit 20)
    beq shim1_dabt_do_store     @ L=0 -> store

    @ Load: read from fake page, write to Rd
    @ TODO: actually read the fake register and write to kernel register
    b shim1_dabt_resume_next

shim1_dabt_do_store:
    @ Store: write to fake page
    @ TODO: get value from Rd and write to fake page
    b shim1_dabt_resume_next

@ ---------------------------------------------------------------------------
@ Resume after faulting instruction
shim1_dabt_resume_next:
    @ Restore saved registers
    ldr r0, dabt_save0
    ldr r1, dabt_save1
    ldr r2, dabt_save2

    @ Skip the faulting instruction
    mrs r3, spsr
    tst r3, #0x20                 @ Thumb?
    subne lr, lr, #4              @ Thumb: LR_abt - 4 = next instruction
    subeq lr, lr, #8              @ ARM: LR_abt - 8 = next instruction

    @ Return to kernel's data-abort continuation
    ldr pc, =KERNEL_DABT_CONT

@ ---------------------------------------------------------------------------
@ IRQ handler (similar to 4.x shim)
shim1_irq:
    @ TODO: implement
    subs pc, lr, #4

@ ---------------------------------------------------------------------------
@ Block device strategy (md0 -> ARM9)
shim1_mdevstrategy:
    @ TODO: implement
    bx lr

@ ---------------------------------------------------------------------------
@ IIC transfer for audio codec
shim1_iic_transfer:
    @ TODO: implement
    bx lr

@ ---------------------------------------------------------------------------
@ L2 invalidate by KVA (for New 3DS)
shim1_l2_inv_kva:
    sub r0, r0, #(VIRT_BASE - PHYS_BASE)
shim1_l2_inv:
    @ TODO: implement for New 3DS
    bx lr

@ ---------------------------------------------------------------------------
@ User panic (SELECT+START)
shim1_user_panic:
    ldr r1, =(_shim1_base + SHIM_PANIC_REQ)
    mov r2, #0
    str r2, [r1]
    mcr p15, 0, r1, c7, c14, 1
    mcr p15, 0, r2, c7, c10, 4
    adr r0, panic1_msg
    ldr r12, =IOS3DS_KPI_PANIC + 1
    blx r12
    b .

panic1_msg:
    .asciz "ios3ds-1x: panic requested from the 3DS (SELECT+START)"
    .balign 4

    .ltorg
