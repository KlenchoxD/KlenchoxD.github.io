# `/dev/dce` ring-slot race — the bug the chain uses

Status: **the 14.04 code is confirmed from the kernel disassembly** in
`D:\handoff-for-dev-2026-12-19\1404-dce-uaf-progress-2026-12-18\research\`
(`ring_alloc_full.txt`, `ring_free_full.txt`). The 14.05 copy of the driver is
**not checked**: no 14.05 kernel is available (see `STATUS.md`).

All RVAs below are 14.04 (base `0xffffffffca688000`).

## Ring slot table

Base `0x245c160`, 4096 slots, stride `0x18`:

| Offset | Field |
|---|---|
| `+0x00` | `buf` (pointer to the 0x4000 buffer) |
| `+0x08` | `state` (`0` free, `2` busy) |
| `+0x10` | `softc` |

`ring_alloc` scans with `i*0x18` until `state == 0` (`0x51b660`,
`cmp dword ptr [rbx+r12+0x18008], 0`) and stops at `0x51b78f` if no slot is
free, returning `0x10`.

## `ring_alloc` (0x51b510)

1. Locks the softc mutex (`0x51b544`, call `0x379010`) and keeps it held.
2. Wait loop at `0x51b590`: it retries while any of these is true —
   `[thread+0x339]` (current thread preemption flag, via `gs:[0]`),
   `[softc+0x30]` (`jg 0`, per-softc active counter),
   `[0x245be08]` (global active counter).
   `msleep(mtx, mtx, 0x1000, "dceffmmi", 100)` at `0x51b5da` (`0x140110`).
   Note: on `msleep` return `4` or `-1` it leaves with `-1` at `0x51b5e9`,
   so it does not retry forever on an error.
3. Virgin slot (`buf == NULL`, `0x51b680`): increments the per-softc counter
   (`[softc+0x30] = eax + 1`), increments the global counter (`0x51b693`),
   unlocks (`0x51b6e6`, `0x3792c0`), `malloc(0x4000)` (`0x466890`),
   `0x5283f0(softc, 0x2813)` to decrement both counters and wake sleepers,
   stores the buffer in the slot (`0x51b719`).
4. Recycled slot (`buf != NULL`, `0x51b721`): uses the buffer already in the
   slot and **never touches either active counter**.
5. Both paths reach `0x51b721` → `0x51b726`: `bzero(buf, 0x4000)`
   (`0x2bda00`, the same routine UMA uses to zero a fresh item), then
   `state = 2`, `softc = softc`, and the buffer is handed to user space.

## `ring_free` (0x519f50)

`ring_free(index, buf)`:

1. `state = 0` and `softc = NULL` under the lock (`0x519ff3`/`0x51a006`).
2. Unlocks (`0x51a024`).
3. Tail-jumps to `0x135df0(buf, index << 14, index << 14 + 0x4000)` — the
   refcounted block release — using the **buffer argument**, not the slot.

So the slot keeps its `buf` pointer after the free. That is the trap: a freed
slot still looks like a recycled slot to `ring_alloc`.

## Why it corrupts memory

The active counters guard only the virgin-path `malloc` window. The free path
never takes them, and the recycled path never increments them. So this order
loses the buffer:

1. Destroy thread: `state = 0`, drops the lock, is on its way to the release.
2. Alloc thread: scans, sees `state == 0` and `buf != NULL`, takes the
   recycled path — no wait, no counter.
3. Both threads own the same `0x4000` buffer: one releases it, the other
   `bzero`s it, marks the slot busy and maps it back to user space.

That is a use-after-free/double-free of a ring slot and its buffer. The
physical memory can go to another kernel consumer while the DCE fd still has
it mapped and writable, so it becomes attacker-controlled kernel memory.

## Where it leads

The same ioctl does `malloc(0x630)` for the DCE node, and the fd-table growth
does `malloc(0x490)`. Both land in size class 7 (`"2048"`) of the UMA
dispatcher. A freed node can come back as the descriptor table, so the
overlapping write can redirect an fd entry. `probe3` tests exactly that:
`fd_ofiles[3] == 0x4000`, the fake `struct file`, which gives the fake `f_ops`
path to ring-0 code.

Second, independent bug in the same driver, not used by the chain:
`aio_multi_delete` frees the AIO request but leaves the id resolvable, so the
id can be deleted twice.

## Timing target

The win needs main's create to be in the recycled-slot scan while w2's destroy
is between the unlock and the buffer release. The scan-to-`bzero` window is
short (microseconds), so the destroy must land just before the scan.

This is why the runs that ever worked are the ones where main blocks in the
counter wait (`m1` of several ms): the sleep is how main arrives right behind
the destroy, not a sign of the window itself.

Note for the harness: `HANDOFF-NOTES.md` §1 still says the helpers must land
on virgin slots and that padding exists to force that. With this model the
recycled path is the path to aim at, and the padding assumption works against
it. That contradiction is not resolved yet.

## For 14.05

Every one of these RVAs, the slot base, the `msleep` string and the size
classes must be re-derived from a 14.05 kernel. Do not copy them.
