//
// Copyright (c) 2011-2017, ARM Limited. All rights reserved.
// SPDX-License-Identifier: BSD-2-Clause-Patent
//

#include <AsmMacroLib.h>

#include <AArch64/AArch64.h>

//
// HCR_EL2 Bits
//
.set HCR_FIQ_BIT,    (1 << 3)
.set HCR_IRQ_BIT,    (1 << 4)
.set HCR_SERROR_BIT, (1 << 5)

ASM_FUNC (SetupExceptionLevel1)
  // Re-Configure Access Control
  mov   x0, #CPACR_DEFAULT
  b     ASM_PFX (ArmWriteCpacr)

ASM_FUNC (SetupExceptionLevel2)
  // Clear SCTRL_EL2
  msr   sctlr_el2, xzr

  // Get current Hypervisor Configuration
  mrs   x0, hcr_el2

  // g0245d v497: DO NOT redirect physical IRQ/FIQ/SError to EL2.
  // XNU runs at EL1 and never programs HCR_EL2, so with IMO/FMO/AMO set
  // every interrupt is delivered to an EL2 vector that no longer exists
  // after handoff, and EL1 never sees a single IRQ.
  bic   x0, x0, #HCR_FIQ_BIT
  bic   x0, x0, #HCR_IRQ_BIT
  bic   x0, x0, #HCR_SERROR_BIT

  // Write new Hypervisor Configuration
  msr   hcr_el2, x0

  // g0245d v533: if we are still at EL3, give the whole GIC to the
  // non-secure world before the drop.  The kernel cannot do this: DS is
  // Secure-only and PPI 27 stays out of reach while the GIC is in the
  // two-security-state configuration the boot chain left behind.
  mrs   x2, CurrentEL
  cmp   x2, #(3 << 2)
  b.ne  95f

  // --- distributor: ARE, then DS, then EnableGrp1
  movz  x1, #0x09bc, lsl #16
  ldr   w4, [x1]
  orr   w4, w4, #(1 << 4)
  str   w4, [x1]
  orr   w4, w4, #(1 << 6)
  str   w4, [x1]
  orr   w4, w4, #(1 << 1)
  str   w4, [x1]
  mov   w5, #0x2000
90:
  ldr   w6, [x1]
  tbnz  w6, #31, 91f
  subs  w5, w5, #1
  b.ne  90b
91:
  // --- every SPI belongs to Group 1
  add   x7, x1, #0x0080
  mov   w5, #32
  mov   w6, #-1
92:
  str   w6, [x7], #4
  subs  w5, w5, #1
  b.ne  92b

  // --- redistributors: wake, then all SGIs/PPIs to Group 1
  movz  x8, #0x09c0, lsl #16
  mov   x9, #8
93:
  ldr   w10, [x8, #0x14]
  bic   w10, w10, #2
  str   w10, [x8, #0x14]
  add   x11, x8, #0x10000
  mov   w10, #-1
  str   w10, [x11, #0x80]
  str   wzr, [x11, #0x84]
  ldr   w12, [x8, #0x8]
  tbnz  w12, #4, 94f
  add   x8, x8, #0x20000
  subs  x9, x9, #1
  b.ne  93b
94:
  dsb   sy
95:

  // Setup EL1 Exceptions
  tst   x0, #ARM_HCR_E2H
  b.ne  SetupExceptionLevel1

  // Enable Architectural Features
  mov   x0, #AARCH64_CPTR_DEFAULT
  msr   cptr_el2, x0

  ret

ASM_FUNCTION_REMOVE_IF_UNREFERENCED
