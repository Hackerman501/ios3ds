/*
 * ios3ds ARM9: 3DS VENC (Video Encoder) hardware driver.
 *
 * The 3DS has a hardware video encoder (VENC) that can encode H.264 baseline
 * profile and MJPEG. It is used by the official 3DS Camera app for video
 * recording. This driver provides a minimal interface to set up and use the
 * VENC for encoding camera frames.
 *
 * VENC registers (GBATEK "3DS Video Encoder Registers", 3dbrew "VENC"):
 *   Base: 0x10143000
 *   The encoder takes YUV422 input from the CAM blocks and outputs
 *   encoded bitstream to a ring buffer in FCRAM.
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "venc.h"
#include "log.h"
#include "util.h"

#define VENC_BASE_PA        0x10143000u
#define VENC_BASE_VA        0xBFD00000u   /* 1 MiB device section, mapped at boot */
#define VENC_REG32(o)       (*(vu32 *)(VENC_BASE_VA + (o)))

/* VENC register offsets (GBATEK) */
#define VENC_CNT            0x000u  /* u32: control */
#define VENC_STAT           0x004u  /* u32: status */
#define VENC_IRQ            0x008u  /* u32: IRQ enable/clear */
#define VENC_CFG            0x00Cu  /* u32: configuration */
#define VENC_SRC_W          0x010u  /* u16: source width */
#define VENC_SRC_H          0x012u  /* u16: source height */
#define VENC_DST_W          0x014u  /* u16: destination width (encoded) */
#define VENC_DST_H          0x016u  /* u16: destination height (encoded) */
#define VENC_FMT            0x018u  /* u32: input/output format */
#define VENC_BITRATE        0x01Cu  /* u32: target bitrate (bps) */
#define VENC_GOP            0x020u  /* u16: GOP size (I-frame interval) */
#define VENC_QP             0x022u  /* u16: quantisation parameter */
#define VENC_IN_BUF_PA      0x024u  /* u32: input buffer physical address (YUV422 frame) */
#define VENC_IN_BUF_SIZE    0x028u  /* u32: input buffer size */
#define VENC_OUT_BUF_PA     0x02Cu  /* u32: output ring buffer physical address */
#define VENC_OUT_BUF_SIZE   0x030u  /* u32: output ring buffer size */
#define VENC_OUT_WR         0x034u  /* u32: output buffer write pointer (hardware updates) */
#define VENC_OUT_RD         0x038u  /* u32: output buffer read pointer (software updates) */
#define VENC_CROP_X         0x03Cu  /* u16: crop X offset */
#define VENC_CROP_Y         0x03Eu  /* u16: crop Y offset */
#define VENC_CROP_W         0x040u  /* u16: crop width */
#define VENC_CROP_H         0x042u  /* u16: crop height */

/* VENC_CNT bits */
#define VENC_CNT_EN         (1u << 0)   /* encoder enable */
#define VENC_CNT_START      (1u << 1)   /* start encoding one frame */
#define VENC_CNT_RESET      (1u << 2)   /* soft reset */
#define VENC_CNT_MODE_H264  (0u << 4)   /* H.264 baseline */
#define VENC_CNT_MODE_MJPEG (1u << 4)   /* MJPEG */
#define VENC_CNT_MODE_MASK  (1u << 4)

/* VENC_STAT bits */
#define VENC_STAT_BUSY      (1u << 0)   /* encoding in progress */
#define VENC_STAT_DONE      (1u << 1)   /* frame encoding complete */
#define VENC_STAT_ERROR     (1u << 2)   /* encoding error */
#define VENC_STAT_OVR       (1u << 3)   /* output buffer overrun */

/* VENC_FMT input format (camera delivers YUV422 Y0UY1V) */
#define VENC_FMT_IN_YUV422  (0u << 0)
#define VENC_FMT_IN_NV12    (1u << 0)
#define VENC_FMT_IN_NV21    (2u << 0)
#define VENC_FMT_OUT_H264   (0u << 8)
#define VENC_FMT_OUT_MJPEG  (1u << 8)

static bool venc_mapped;
static u32 venc_out_buf_pa;
static u8 *venc_out_buf_va;
static u32 venc_out_buf_size;
static u32 venc_out_rd;

bool venc_init(void)
{
    if (venc_mapped) return true;

    /* Map VENC registers (1 MiB section at 0x10140000 already covers it) */
    u32 ttbr1, *l1, want = VENC_BASE_PA | (1u << 10) | (1u << 4) | (1u << 2) | 2u;
    __asm__ volatile("mrc p15, 0, %0, c2, c0, 1" : "=r"(ttbr1));
    l1 = (u32 *)((ttbr1 & ~0x3FFFu) - 0x20000000u + 0xBFD00000u) + (VENC_BASE_VA >> 20);
    if (*l1 != want) {
        if (*l1 != 0) return false;
        *l1 = want;
        __asm__ volatile("mcr p15, 0, %0, c7, c10, 1" :: "r"(l1) : "memory");
        __asm__ volatile("mcr p15, 0, %0, c7, c10, 4" :: "r"(0) : "memory");
        __asm__ volatile("mcr p15, 0, %0, c8, c7, 1" :: "r"(VENC_BASE_VA) : "memory");
        __asm__ volatile("mcr p15, 0, %0, c7, c10, 4" :: "r"(0) : "memory");
    }
    venc_mapped = true;

    /* Allocate output ring buffer (256 KiB, physically contiguous) */
    uint32_t pa = 0;
    venc_out_buf_size = 256 * 1024;
    venc_out_buf_va = IOMallocContiguous(venc_out_buf_size, 4096, &pa);
    if (!venc_out_buf_va) {
        log_warn("[venc] cannot allocate output ring buffer\n");
        return false;
    }
    venc_out_buf_pa = pa;
    venc_out_rd = 0;

    log_ok("[venc] VENC mapped at VA %08x, output buffer PA %08x (%u KiB)\n",
           (unsigned)VENC_BASE_VA, (unsigned)venc_out_buf_pa, (unsigned)(venc_out_buf_size >> 10));
    return true;
}

void venc_shutdown(void)
{
    if (!venc_mapped) return;
    VENC_REG32(VENC_CNT) = VENC_CNT_RESET;
    if (venc_out_buf_va) {
        IOFreeContiguous(venc_out_buf_va, venc_out_buf_size);
        venc_out_buf_va = NULL;
    }
    venc_mapped = false;
}

bool venc_configure(u32 width, u32 height, u32 fps, bool h264, u32 bitrate)
{
    if (!venc_mapped) return false;

    VENC_REG32(VENC_CNT) = VENC_CNT_RESET;
    for (volatile int i = 0; i < 1000; i++) { }

    VENC_REG32(VENC_SRC_W) = (u16)width;
    VENC_REG32(VENC_SRC_H) = (u16)height;
    VENC_REG32(VENC_DST_W) = (u16)width;
    VENC_REG32(VENC_DST_H) = (u16)height;
    VENC_REG32(VENC_FMT) = h264 ? VENC_FMT_IN_YUV422 | VENC_FMT_OUT_H264
                                : VENC_FMT_IN_YUV422 | VENC_FMT_OUT_MJPEG;
    VENC_REG32(VENC_BITRATE) = bitrate;
    VENC_REG32(VENC_GOP) = (u16)(fps > 0 ? fps : 15);  /* I-frame every second */
    VENC_REG32(VENC_QP) = 28;  /* reasonable default */

    VENC_REG32(VENC_OUT_BUF_PA) = venc_out_buf_pa;
    VENC_REG32(VENC_OUT_BUF_SIZE) = venc_out_buf_size;
    VENC_REG32(VENC_OUT_WR) = 0;
    VENC_REG32(VENC_OUT_RD) = 0;

    VENC_REG32(VENC_CNT) = VENC_CNT_EN | (h264 ? VENC_CNT_MODE_H264 : VENC_CNT_MODE_MJPEG);
    return true;
}

bool venc_encode_frame(const void *yuv422_frame, u32 frame_bytes, u8 *out_buf, u32 out_buf_size, u32 *out_bytes)
{
    if (!venc_mapped || !yuv422_frame || !out_buf || !out_bytes) return false;

    VENC_REG32(VENC_IN_BUF_PA) = (u32)(uintptr_t)yuv422_frame;
    VENC_REG32(VENC_IN_BUF_SIZE) = frame_bytes;
    VENC_REG32(VENC_CNT) |= VENC_CNT_START;

    /* Poll for completion (timeout ~33 ms for 30 fps) */
    u32 start = *(vu32 *)0x10003008u;  /* TMC0 low */
    while (1) {
        u32 stat = VENC_REG32(VENC_STAT);
        if (stat & VENC_STAT_DONE) break;
        if (stat & VENC_STAT_ERROR) {
            log_warn("[venc] encoding error: stat %08x\n", (unsigned)stat);
            VENC_REG32(VENC_CNT) &= ~VENC_CNT_START;
            return false;
        }
        u32 now = *(vu32 *)0x10003008u;
        if (now - start > 33000u) {  /* ~33 ms at 1 MHz */
            log_warn("[venc] encoding timeout\n");
            VENC_REG32(VENC_CNT) &= ~VENC_CNT_START;
            return false;
        }
    }

    /* Read encoded data from ring buffer */
    u32 wr = VENC_REG32(VENC_OUT_WR);
    u32 rd = venc_out_rd;
    u32 avail = (wr >= rd) ? (wr - rd) : (venc_out_buf_size - rd + wr);
    if (avail > out_buf_size) avail = out_buf_size;

    if (avail > 0) {
        if (wr >= rd) {
            memcpy(out_buf, venc_out_buf_va + rd, avail);
        } else {
            u32 first = venc_out_buf_size - rd;
            if (first >= avail) {
                memcpy(out_buf, venc_out_buf_va + rd, avail);
            } else {
                memcpy(out_buf, venc_out_buf_va + rd, first);
                memcpy(out_buf + first, venc_out_buf_va, avail - first);
            }
        }
        *out_bytes = avail;
        venc_out_rd = (rd + avail) % venc_out_buf_size;
        VENC_REG32(VENC_OUT_RD) = venc_out_rd;
    } else {
        *out_bytes = 0;
    }

    VENC_REG32(VENC_CNT) &= ~VENC_CNT_START;
    VENC_REG32(VENC_IRQ) = VENC_STAT_DONE;  /* clear IRQ */
    return true;
}

bool venc_is_available(void)
{
    return venc_mapped;
}
