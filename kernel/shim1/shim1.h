/* ios3ds 1.x shim: shared definitions between assembly and C */
/* SPDX-License-Identifier: GPL-3.0-or-later */

#ifndef _SHIM1_H_
#define _SHIM1_H_

/* Kernel virtual base for iPhone OS 1.x (S5L8900) */
#ifndef IOS3DS_SHIM1_VIRT_BASE
#define IOS3DS_SHIM1_VIRT_BASE    0xC0000000
#endif

/* Physical address where shim is loaded (same as 4.x) */
#define IOS3DS_SHIM1_PHYS_BASE    0x20840000

/* KPI addresses resolved from the staged 1.x kernelcache */
#ifndef IOS3DS_KPI_VIRT_BASE
#define IOS3DS_KPI_VIRT_BASE      IOS3DS_SHIM1_VIRT_BASE
#endif

#ifndef IOS3DS_KPI_KERNEL_DABT_CONT
#define IOS3DS_KPI_KERNEL_DABT_CONT   0xC006540C  /* placeholder, resolved by kpi.py */
#endif

#ifndef IOS3DS_KPI_PANIC
#define IOS3DS_KPI_PANIC            0xC00657F0  /* placeholder, resolved by kpi.py */
#endif

/* S5L8900 register map (physical addresses) */
#define S5L8900_TIMER_BASE      0x18000000
#define S5L8900_VIC_BASE        0x18010000
#define S5L8900_GPIO_BASE       0x18020000
#define S5L8900_POWER_BASE      0x18030000
#define S5L8900_CLKRSTGEN_BASE  0x18040000
#define S5L8900_UART0_BASE      0x18050000
#define S5L8900_CLCD_BASE       0x18060000
#define S5L8900_NAND_BASE       0x18070000
#define S5L8900_OTG_BASE        0x18080000
#define S5L8900_TOUCH_BASE      0x18090000
#define S5L8900_ACCEL_BASE      0x180A0000

/* S5L8900 Timer (OSCR + TCU) registers */
#define S5L8900_OSCR            0x00    /* OS Counter Register (read) */
#define S5L8900_OSMR0           0x04    /* OS Match Register 0 */
#define S5L8900_OSMR1           0x08
#define S5L8900_OSMR2           0x0C
#define S5L8900_OSMR3           0x10
#define S5L8900_OSCR_WR         0x14    /* OS Counter Register (write) */
#define S5L8900_OSSR            0x18    /* OS Status Register */
#define S5L8900_OWER            0x1C    /* OS Watchdog Enable Register */
#define S5L8900_OIER            0x20    /* OS Interrupt Enable Register */

/* S5L8900 VIC (PL192) registers */
#define S5L8900_VIC_IRQ_STATUS      0x00
#define S5L8900_VIC_FIQ_STATUS      0x04
#define S5L8900_VIC_RAW_INTR        0x08
#define S5L8900_VIC_INT_SELECT      0x0C
#define S5L8900_VIC_INT_ENABLE      0x10
#define S5L8900_VIC_INT_EN_CLEAR    0x14
#define S5L8900_VIC_SOFT_INT        0x18
#define S5L8900_VIC_SOFT_INT_CLEAR  0x1C
#define S5L8900_VIC_PROTECTION      0x20
#define S5L8900_VIC_VECT_ADDR       0x30
#define S5L8900_VIC_DEF_VECT_ADDR   0x34
#define S5L8900_VIC_VECT_ADDR_BASE  0x100   /* 0x100-0x13C: 16 vector addresses */
#define S5L8900_VIC_VECT_CTRL_BASE  0x200   /* 0x200-0x23C: 16 vector controls */
#define S5L8900_VIC_PERIPH_ID0      0xFE0
#define S5L8900_VIC_PERIPH_ID1      0xFE4
#define S5L8900_VIC_PERIPH_ID2      0xFE8
#define S5L8900_VIC_PERIPH_ID3      0xFEC
#define S5L8900_VIC_PCELL_ID0       0xFF0
#define S5L8900_VIC_PCELL_ID1       0xFF4
#define S5L8900_VIC_PCELL_ID2       0xFF8
#define S5L8900_VIC_PCELL_ID3       0xFFC

/* S5L8900 UART0 (PL011) registers */
#define S5L8900_UART_DR         0x00
#define S5L8900_UART_RSR        0x04
#define S5L8900_UART_ECR        0x04
#define S5L8900_UART_FR         0x18
#define S5L8900_UART_ILPR       0x20
#define S5L8900_UART_IBRD       0x24
#define S5L8900_UART_FBRD       0x28
#define S5L8900_UART_LCR_H      0x2C
#define S5L8900_UART_CR         0x30
#define S5L8900_UART_IFLS       0x34
#define S5L8900_UART_IMSC       0x38
#define S5L8900_UART_RIS        0x3C
#define S5L8900_UART_MIS        0x40
#define S5L8900_UART_ICR        0x44
#define S5L8900_UART_DMACR      0x48
#define S5L8900_UART_ITCR       0x80
#define S5L8900_UART_ITIP       0x84
#define S5L8900_UART_ITOP       0x88
#define S5L8900_UART_TDR        0x8C

/* UART flags */
#define UART_FR_TXFF    (1 << 5)
#define UART_FR_RXFE    (1 << 4)
#define UART_FR_BUSY    (1 << 3)

/* S5L8900 CLCD (PL110) registers */
#define S5L8900_CLCD_TIMING0    0x00
#define S5L8900_CLCD_TIMING1    0x04
#define S5L8900_CLCD_TIMING2    0x08
#define S5L8900_CLCD_TIMING3    0x0C
#define S5L8900_CLCD_CTRL       0x10
#define S5L8900_CLCD_STATUS     0x14
#define S5L8900_CLCD_INT_CLR    0x18
#define S5L8900_CLCD_INT_SET    0x1C
#define S5L8900_CLCD_INT_MASK   0x20
#define S5L8900_CLCD_MUX_CTRL   0x24
#define S5L8900_CLCD_START_ADDR 0x28
#define S5L8900_CLCD_CURSOR_START 0x2C
#define S5L8900_CLCD_CURSOR_POS   0x30
#define S5L8900_CLCD_CURSOR_SIZE  0x34
#define S5L8900_CLCD_PALETTE_ADDR 0x200

/* CLCD control bits */
#define CLCD_CTRL_LCDEN     (1 << 0)
#define CLCD_CTRL_LCDBPP_16 (5 << 1)   /* 16 bpp */
#define CLCD_CTRL_LCDBPP_24 (6 << 1)   /* 24 bpp */
#define CLCD_CTRL_LCDBPP_32 (7 << 1)   /* 32 bpp */
#define CLCD_CTRL_BGR       (1 << 8)
#define CLCD_CTRL_LCDTFT    (1 << 9)
#define CLCD_CTRL_LCDMONO8  (1 << 10)

/* S5L8900 GPIO registers */
#define S5L8900_GPIO_P0_DIR     0x00
#define S5L8900_GPIO_P0_DATA    0x04
#define S5L8900_GPIO_P1_DIR     0x08
#define S5L8900_GPIO_P1_DATA    0x0C
#define S5L8900_GPIO_P2_DIR     0x10
#define S5L8900_GPIO_P2_DATA    0x14
#define S5L8900_GPIO_P3_DIR     0x18
#define S5L8900_GPIO_P3_DATA    0x1C
#define S5L8900_GPIO_P4_DIR     0x20
#define S5L8900_GPIO_P4_DATA    0x24
#define S5L8900_GPIO_P5_DIR     0x28
#define S5L8900_GPIO_P5_DATA    0x2C
#define S5L8900_GPIO_P6_DIR     0x30
#define S5L8900_GPIO_P6_DATA    0x34
#define S5L8900_GPIO_P7_DIR     0x38
#define S5L8900_GPIO_P7_DATA    0x3C
#define S5L8900_GPIO_INT_EN     0x40
#define S5L8900_GPIO_INT_MASK   0x44
#define S5L8900_GPIO_INT_TYPE   0x48
#define S5L8900_GPIO_INT_POL    0x4C
#define S5L8900_GPIO_INT_CLR    0x50
#define S5L8900_GPIO_INT_STATUS 0x54

/* S5L8900 Power Management registers */
#define S5L8900_PM_PWR_CON      0x00
#define S5L8900_PM_PWR_ISO      0x04
#define S5L8900_PM_PWR_STATUS   0x08
#define S5L8900_PM_RST_CON      0x0C
#define S5L8900_PM_RST_STATUS   0x10
#define S5L8900_PM_SLEEP        0x14
#define S5L8900_PM_WAKEUP       0x18
#define S5L8900_PM_BATTERY      0x1C

/* S5L8900 Clock/Reset Generator registers */
#define S5L8900_CLK_GATE0       0x00
#define S5L8900_CLK_GATE1       0x04
#define S5L8900_CLK_GATE2       0x08
#define S5L8900_RST_GATE0       0x0C
#define S5L8900_RST_GATE1       0x10
#define S5L8900_RST_GATE2       0x14
#define S5L8900_PLL_CON0        0x18
#define S5L8900_PLL_CON1        0x1C
#define S5L8900_PLL_CON2        0x20
#define S5L8900_PLL_CON3        0x24
#define S5L8900_CLK_DIV0        0x28
#define S5L8900_CLK_DIV1        0x2C
#define S5L8900_CLK_DIV2        0x30

/* S5L8900 NAND/FTL registers */
#define S5L8900_NAND_CMD        0x00
#define S5L8900_NAND_ADDR       0x04
#define S5L8900_NAND_DATA       0x08
#define S5L8900_NAND_CTRL       0x0C
#define S5L8900_NAND_STATUS     0x10
#define S5L8900_NAND_ECC        0x14
#define S5L8900_NAND_IRQ_EN     0x18
#define S5L8900_NAND_IRQ_STATUS 0x1C

/* S5L8900 USB OTG registers */
#define S5L8900_OTG_GOTGCTL     0x000
#define S5L8900_OTG_GOTGINT     0x004
#define S5L8900_OTG_GAHBCFG     0x008
#define S5L8900_OTG_GUSBCFG     0x00C
#define S5L8900_OTG_GRSTCTL     0x010
#define S5L8900_OTG_GINTSTS     0x014
#define S5L8900_OTG_GINTMSK     0x018
#define S5L8900_OTG_GRXSTSR     0x01C
#define S5L8900_OTG_GRXSTSP     0x020
#define S5L8900_OTG_GRXFSIZ     0x024
#define S5L8900_OTG_GNPTXFSIZ   0x028
#define S5L8900_OTG_GNPTXSTS    0x02C
#define S5L8900_OTG_GPVNDCTL    0x030
#define S5L8900_OTG_GPVNDSTS    0x034
#define S5L8900_OTG_GPVNDCTL1   0x038
#define S5L8900_OTG_GPVNDSTS1   0x03C
#define S5L8900_OTG_GPVNDCTL2   0x040
#define S5L8900_OTG_GPVNDSTS2   0x044
#define S5L8900_OTG_GPVNDCTL3   0x048
#define S5L8900_OTG_GPVNDSTS3   0x04C

/* S5L8900 Touchscreen (Zephyr/AD7877) registers */
#define S5L8900_TOUCH_CTRL      0x00
#define S5L8900_TOUCH_DATA_X    0x04
#define S5L8900_TOUCH_DATA_Y    0x08
#define S5L8900_TOUCH_DATA_Z1   0x0C
#define S5L8900_TOUCH_DATA_Z2   0x10
#define S5L8900_TOUCH_IRQ_EN    0x14
#define S5L8900_TOUCH_IRQ_STATUS 0x18

/* S5L8900 Accelerometer (LIS302DL) registers */
#define S5L8900_ACCEL_CTRL1     0x00
#define S5L8900_ACCEL_CTRL2     0x01
#define S5L8900_ACCEL_CTRL3     0x02
#define S5L8900_ACCEL_HP_FILTER 0x03
#define S5L8900_ACCEL_STATUS    0x04
#define S5L8900_ACCEL_OUT_X     0x05
#define S5L8900_ACCEL_OUT_Y     0x06
#define S5L8900_ACCEL_OUT_Z     0x07

/* Fake register page base (in AXI WRAM) */
#define SHIM1_FAKEIO_BASE       0x1FFB0000
#define SHIM1_FAKEIO_PAGES      24

#endif /* _SHIM1_H_ */
