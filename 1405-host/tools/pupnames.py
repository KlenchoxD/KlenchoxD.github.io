#!/usr/bin/env python3
"""Public PUP segment-id names, shared by the PUP tools.

These names come from the public PUP id table (SocraticBliss
PS4_Dec_PUP_Info.py). They are labels from that table, NOT read from the bytes
of a segment. Keep this table in one place so the tools cannot drift apart.
"""

PUBLIC_NAMES = {
    0x005: "coreos.slb",
    0x006: "system.img",
    0x007: "eap_kernel.slb",
    0x00C: "system_ex.img",
    0x101: "eula.xml",
}

NOTE = "public id table, not read from the bytes"


def label(seg_id, with_note=False):
    """Return ' *name' for a known id, or '' for an unknown one."""
    name = PUBLIC_NAMES.get(seg_id)
    if not name:
        return ""
    return f" *{name} ({NOTE})" if with_note else f" *{name}"
