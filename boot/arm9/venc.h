/*
 * ios3ds ARM9: 3DS VENC (Video Encoder) hardware driver interface.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include "ios3ds.h"

/* Initialise the VENC hardware and allocate output ring buffer.
   Must be called before any other venc_* function. */
bool venc_init(void);

/* Shut down the VENC and free the output buffer. */
void venc_shutdown(void);

/* Configure the encoder for a given resolution, frame rate, and codec.
   h264 = true for H.264 baseline, false for MJPEG.
   bitrate in bits per second (e.g., 2000000 for 2 Mbps). */
bool venc_configure(u32 width, u32 height, u32 fps, bool h264, u32 bitrate);

/* Encode a single YUV422 frame (CAM_FRAME_BYTES bytes, 320x240 Y0UY1V).
   out_buf must be at least out_buf_size bytes.
   Returns true on success, *out_bytes set to encoded size. */
bool venc_encode_frame(const void *yuv422_frame, u32 frame_bytes,
                       u8 *out_buf, u32 out_buf_size, u32 *out_bytes);

/* Check if VENC hardware is available and initialised. */
bool venc_is_available(void);
