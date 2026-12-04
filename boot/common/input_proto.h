/*
 * ios3ds input mailbox: 3DS buttons + touch panel, ARM9 -> XNU shim -> iOS daemon.
 * Shared by arm9/tsc.c (producer), shim/input.c (kernel side) and
 * daemon/input.c (userland consumer, which gets a byte copy through
 * sysctl kern.ios3ds_input). See docs/input-design.md.
 *
 * Definitions are now in boot/common/ios3ds.h. This file is kept for
 * backward compatibility.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#pragma once
#include "ios3ds.h"
