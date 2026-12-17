# SPDX-License-Identifier: MIT
"""65816 map writes from the checked 1176 wire format. M=8, X/Y=16 on entry."""
def prepare(c, header, prefix):
    """Prepare Y, X and first entry while waiting for VBlank. M=8 on return."""
    m=c.absolute
    c.emit(0xc2,0x20)
    m(0xad,header+6)
    m(0x29,0x7fff)
    c.emit(0x0a,0x85,0x30)
    c.emit(0x18)
    m(0x69,header+8)
    c.emit(0xa8,0xa5,0x30)
    m(0x29,6)
    for j in (1,2,3,0):
        if j:
            m(0xc9,(4-j)*2)
            c.branch(0xd0,f"{prefix}_check{j}")
        m(0xa2,(-2*j)&65535)
        m(0xa9,0)
        c.jumps.append((len(c.data)-2,f"{prefix}_lane{j}"))
        c.emit(0x85,0x34)
        if j:
            c.branch(0x80,f"{prefix}_prepared")
            c.label(f"{prefix}_check{j}")
    c.label(f"{prefix}_prepared")
    c.emit(0xe2,0x20)


def emit(c, header, base, prefix, threshold):
    assert threshold in (2,3,4,5,39) and base & 1023 == 0
    m=c.absolute
    def label(k):
        return f"{prefix}_{k}"
    def mark(k):
        c.label(label(k))
    def branch(op,k):
        c.branch(op,label(k))
    c.emit(0xe2,0x20,0x6c,0x34,0) # JMP through the selected lane
    for j in range(4):
        mark(f"lane{j}")
        # A $6060 byte of exactly one grants one complete span.
        m(0xad,0x6060)
        c.emit(0x3a)
        branch(0xf0,f"ok{j}")
        c.jump("reject")
        mark(f"ok{j}")
        c.emit(0xc2,0x20)
        m(0xbd,header+8+j*2)
        m(0xc9,0x0800)
        branch(0xb0,f"multiple{j}")
        # Word length 1 occupies bit 10. Left-page destinations must clear it.
        if not base&1024:
            m(0x29,1023)
        m(0x09,base)
        m(0x8d,0x2116)
        mark(f"put1_{j}")
        m(0xb9,0)
        m(0x8d,0x2118)
        c.emit(0xc8,0xc8)
        branch(0x80,f"advance{j}")
        mark(f"multiple{j}")
        # Compare before dropping the length bits. Carry survives AND/ORA/STA.
        if threshold!=2:
            m(0xc9,1024*threshold)
        c.emit(0x48)
        m(0x29,1023)
        m(0x09,base)
        m(0x8d,0x2116)
        c.emit(0x68)
        if threshold!=2:
            branch(0xb0,f"dma{j}")
            if threshold in (5,39):
                if threshold==39:
                    m(0xc9,5*1024)
                    branch(0x90,f"small{j}")
                    # General direct baseline, including 5..38 words.
                    c.emit(0xeb)
                    m(0x29,0xfc)
                    c.emit(0x4a,0x4a,0x85,0x32)
                    mark(f"copy{j}")
                    m(0xb9,0)
                    m(0x8d,0x2118)
                    c.emit(0xc8,0xc8,0xc6,0x32)
                    branch(0xd0,f"copy{j}")
                    branch(0x80,f"advance{j}")
                    mark(f"small{j}")
                m(0xc9,4*1024)
                branch(0x90,f"test3_{j}")
                for _ in range(2):
                    m(0xb9,0)
                    m(0x8d,0x2118)
                    c.emit(0xc8,0xc8)
                branch(0x80,f"put2_{j}")
                mark(f"test3_{j}")
            if threshold>=4:
                m(0xc9,3*1024)
                branch(0x90,f"put2_{j}")
                m(0xb9,0)
                m(0x8d,0x2118)
                c.emit(0xc8,0xc8)
            mark(f"put2_{j}")
            for _ in range(2):
                m(0xb9,0)
                m(0x8d,0x2118)
                c.emit(0xc8,0xc8)
            branch(0x80,f"advance{j}")
        mark(f"dma{j}")
        # High byte of the packed tag contains length << 2 and two offset bits.
        c.emit(0xeb)
        m(0x29,0xfc)
        c.emit(0x4a)
        m(0x8d,0x4305)
        m(0x8c,0x4302)
        c.emit(0xe2,0x20)
        c.store(0x420b,1)
        m(0xac,0x4302)
        branch(0x80,f"next_lane{j}")
        mark(f"advance{j}")
        c.emit(0xe2,0x20)
        mark(f"next_lane{j}")
    c.emit(0xc2,0x20,0x8a,0x18)
    m(0x69,8)
    c.emit(0xaa,0xe4,0x30,0xe2,0x20)
    branch(0xf0,"end")
    c.jump(label("lane0"))
    mark("end")
