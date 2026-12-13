# SPDX-License-Identifier: MIT
"""65816 read-only check of the inactive map region using reverse DMA."""


def readback(c):
    m = c.absolute
    # A receipt of 8 bytes is the identity header with zero ranges.
    c.emit(0xa5,0x40,0xc9,8)
    c.branch(0xf0,"verify_left")
    c.emit(0xa5,0x42,0xc9,8)
    c.branch(0xf0,"verify_right")
    c.jump("verified_target")

    c.label("verify_left")
    c.store(0x606c,1)
    c.emit(0xc2,0x20,0xa5,0x4c)
    c.branch(0x80,"set_read_address")
    c.label("verify_right")
    c.store(0x606c,2)
    c.emit(0xc2,0x20,0xa5,0x4c,0x18)
    m(0x69,1024)
    c.label("set_read_address")
    m(0x8d,0x2116)
    # Prime VRAM read buffer and increment VMADD before the alternating
    # $2139/$213a reads. No write to the skipped VRAM region occurs.
    c.emit(0xe2,0x20)
    m(0xad,0x213a)
    c.emit(0xc2,0x20)
    for reg,value in ((0x4320,0x3981),(0x4322,0x6000),(0x4325,1536)):
        m(0xa9,value)
        m(0x8d,reg)
    c.emit(0xe2,0x20)
    c.store(0x4324,0x40)
    c.store(0x420b,4)
    m(0xad,0x606d)
    c.emit(0xc9,1)
    c.branch(0xf0,"verified_target")
    c.jump("reject")
    c.label("verified_target")



def fixed_right(c, header, target, prefix, require):
    """Use 1180's original four-lane writer for its supported right-map shapes."""
    from measure_nes_port1165 import emit_span1180
    m = c.absolute
    for count in (8, 24):
        arm = f"{prefix}_n{count}_"
        c.emit(0xc2,0x20)
        m(0xad,header+6)
        m(0x29,0x7fff)
        m(0xc9,count)
        c.emit(0xe2,0x20)
        c.branch(0xf0,arm+"match")
        c.jump(arm+"next")
        c.label(arm+"match")
        m(0xa2,0)
        m(0xa0,header+8+2*count)

        def live(label):
            m(0xad,0x6060)
            c.emit(0xc9,1)
            require(0xf0,label)

        emit_span1180(c,header,target,count,arm,live,require)
        c.label(arm+"span_end")
        c.jump(prefix+"_done")
        c.label(arm+"next")
