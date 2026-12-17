# SPDX-License-Identifier: MIT
"""Emit WRAM-port reverse DMA to the board. A remains eight-bit at the boundary."""


def transfer(c, prior, live_map=False):
    label = "base" if prior else "snapshot"
    m = c.absolute
    for region in (0, 1):
        other = f"{label}_skip{region}"
        c.emit(0xa5, 0x40 + region * 2, 0xc9, 8)
        c.branch(0xd0, other)
        if prior:
            c.store(0x606c, 0x12)
        else:
            c.store(0x606c, 0)
            c.emit(0xa5, 0x48, 0x0a, 0x09, 0x20 + region)
            m(0x8d, 0x606c)
        c.emit(0xc2, 0x20)
        for reg, value in ((0x2181, (0x6000 if prior else 0x4000) + region * 2048),
                           (0x4320, 0x8080), (0x4322, 0x7000 if prior else 0x6800),
                           (0x4325, 1536)):
            if live_map and reg==0x2181:
                if prior:
                    c.emit(0xa6,0x4f,0xb5,0x62)
                else:
                    c.emit(0xa5,0x60)
                c.emit(0x18);m(0x69,region*2048)
            else:
                m(0xa9, value)
            m(0x8d, reg)
        c.emit(0xe2, 0x20)
        c.store(0x2183, int(live_map))
        c.store(0x4324, 0x40)
        c.store(0x420b, 4)
        if prior:
            m(0xad, 0x606d)
            c.emit(0xc9, 3)
            c.branch(0xf0, other)
            c.jump("reject")
        else:
            c.store(0x606c, 0x11)
        c.label(other)
