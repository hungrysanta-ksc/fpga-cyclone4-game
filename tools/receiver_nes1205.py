# SPDX-License-Identifier: MIT
"""Native 65816 measurement ROM. The cart window is supplied by the RTL replay."""
import measure_nes_port1165 as snes


def image(continuous=False, prefixes=False, fast_blank=False, echo_registers=False, service=None, *, recovery=None):
    base = 0x8000 if recovery is None else 0xa000
    c = snes.Code(base)
    m = c.absolute

    overlap = service and getattr(service.__self__,"overlap",False) if hasattr(service,"__self__") else False

    reuse_pair = overlap and getattr(service.__self__,"reuse_pair",False)
    gate_map = overlap and getattr(service.__self__,"gate_map",False)
    fixed_map = overlap and getattr(service.__self__,"fixed_map",False)

    compact = prefixes and overlap and getattr(service.__self__,"compact_prefix",False)
    permit = getattr(getattr(service,"__self__",None),"map_permit",False)
    if permit and not (compact and fast_blank and reuse_pair and fixed_map):
        raise ValueError("map permit requires checked prefixes, fast beam and dedicated map DMA")

    runtime=getattr(getattr(service,"__self__",None),"runtime_list",None)
    if runtime:
        import receiver_nes_list1240 as commands
        assert compact and fixed_map and fast_blank and echo_registers and not permit

    def serve(wait=False):
        if not overlap:
            return
        # $94 is local to this ROM. The header, payload and returned
        # identity are still processed by the ordinary service routine.
        here="sent"+str(len(c.data))
        c.emit(0xa5,0x94)
        c.branch(0xd0,here)
        if not wait:
            m(0xad,0x6000)
            c.branch(0xf0,here)
        c.emit(0x20,0,0)
        c.jumps.append((len(c.data)-2,"scroll1228"))
        c.label(here)

    def word(addr, val):
        m(0xa9, val)
        m(0x8d, addr)

    def require(op, label):
        c.branch(op, label)
        c.jump("reject")
        c.label(label)

    def live(label):
        # The first poll after channel 4 must include the OAM read receipt.
        tail = label=="arm_hdma" and getattr(getattr(service,"__self__",None),"oam_tail",False)
        m(0xad, 0x606c if tail else 0x6060)
        require(0xd0, label)

    def window(name, limit):
        c.label(name)
        if gate_map and name=="map_blank":
            # Spin on HVBJOY outside VBlank, then admit using the same
            # latched scanline and STOP checks as the original consumer.
            m(0xad,0x4212)
            c.branch(0x10,name)
        m(0xad, 0x213f)
        m(0xad, 0x2137)
        m(0xad, 0x213d)
        if fast_blank:
            # Even a 313-line field wraps to low bytes 0..56. A low
            # byte in [225, limit) cannot be from lines 256 and up.
            # STAT78 above resets the counter read flip-flop each pass.
            assert 225 < limit <= 255
            c.emit(0xc9, 225)
            c.branch(0x90, name)
            c.emit(0xc9, limit)
            c.branch(0xb0, name)
            return
        c.emit(0x85, 0x58)
        m(0xad, 0x213d)
        c.emit(0x29, 1)
        c.branch(0xd0, name)
        c.emit(0xa5, 0x58, 0xc9, 225)
        c.branch(0x90, name)
        c.emit(0xc9, limit)
        c.branch(0xb0, name)

    c.emit(0x78,0x18,0xfb,0xc2,0x30)
    m(0xa2,0x1fff)
    c.emit(0x9a,0xa9,0,0,0x5b,0xe2,0x20)
    for k,v in ((0x4200,0),(0x4201,128),(0x2115,128),(0x2100,15)):
        c.store(k,v)
    c.emit(0xc2,0x20)
    if fixed_map:
        # DMA0 is dedicated to WRAM journal -> VMADD/VMDATA. DMAP,
        # BBAD and A1B survive every normal DMA; A1T and DAS do not.
        word(0x4300,0x1604)
    for k,v in ((0x52,906),(0x54,905),(0x48,0)):
        word(k,v)
    c.emit(0xe2,0x20)
    if fixed_map:c.store(0x4304,0x7e)
    c.store(0x22,0x7f)
    c.store(0x26,0x7f)
    if continuous:
        c.store(0x5a,1)
    if service:
        c.emit(0x64,0x90,0x64,0x91)
    if runtime:commands.setup(c)
    c.label("frame")
    c.emit(0xea)
    if overlap:
        c.emit(0x64,0x94)
        c.emit(0xa5,0x5a)
        c.branch(0xf0,"ready")
        serve(True)
    elif service:
        service(c,require)
    if continuous:
        c.emit(0xa5,0x5a)
        c.branch(0xf0,"ready")
        c.emit(0x64,0x5a)
    if runtime:c.jump("ready")  # Early polling still obeys $6069.
    c.label("lead")
    m(0xad,0x213f)
    m(0xad,0x2137)
    m(0xad,0x213d)
    c.emit(0xc5,0x4e)
    c.branch(0xd0,"lead")
    c.label("ready")
    m(0xad,0x6068)
    c.label("poll")
    serve()
    live("poll_live")
    m(0xad,0x6069)
    c.branch(0xf0,"poll")
    c.emit(0xc2,0x20,0xa5,0x48,0x49,1,0,0x85,0x48,0x0a,0xaa,0x86,0x4f)
    m(0xbd,0x52)
    c.emit(0x85,0x44)
    c.long(0xaf,0x410400)
    c.emit(0x85,0x46)  # selected source generation, independent of bank
    c.emit(0xa5,0x48)
    c.branch(0xf0,"even")
    word(0x20,0x1000)
    word(0x24,0x3000)
    word(0x4c,0x6000)
    c.branch(0x80,"init")
    c.label("even")
    word(0x20,0)
    word(0x24,0x2000)
    word(0x4c,0x4000)
    c.label("init")
    word(0x74,0)
    c.label("chunk")
    for i,dp,label in ((0,0x46,"source"),(2,0x44,"base"),(4,0x48,"target"),(6,0x74,"ordinal")):
        c.long(0xaf,0x410400+i)
        c.emit(0xc5,dp)
        require(0xf0,label)
    c.long(0xaf,0x410408)
    m(0xc9,129)
    require(0x90,"bound")
    if prefixes:
        # Check cumulative size before either WRAM mirror can be touched.
        if compact:
            # X is free until the first record. A terminal zero count
            # changes neither the checked total nor either WRAM mirror.
            c.emit(0xaa)
            c.branch(0xf0,"consumed")
            c.emit(0x18,0x65,0x74)
        else:
            c.emit(0x85,0x7a,0x18,0x65,0x74)
        m(0xc9,129)
        require(0x90,"total")
        if compact:c.emit(0x8a)  # TXA, 16-bit count
        else:c.emit(0xa5,0x7a)
    c.emit(0x0a,0x85,0x76)
    m(0xa2,0)
    c.label("loop")
    c.emit(0xe4,0x76)
    c.branch(0xf0,"consumed")
    c.long(0xbf,0x410000)
    c.long(0xdf,0x410100)
    require(0xf0,"offset")
    m(0xc9,4096)
    require(0x90,"range")
    c.emit(0xa8,0xe2,0x20)
    c.long(0xbf,0x410200)
    c.long(0xdf,0x410300)
    require(0xf0,"value")
    c.emit(0x97,0x20)
    c.long(0xbf,0x410300)
    c.emit(0x97,0x24,0xd7,0x20)
    require(0xf0,"check_byte")
    # Align both WRAM references, assemble VMADD and the checked pair.
    c.emit(0xc2,0x20,0x98)
    m(0x29,0xfffe)
    c.emit(0xa8,0x4a,0x18,0x65,0x4c,0x85,0x84,0xda,0xa5,0x74,0x0a,0x0a,0xaa,0xa5,0x84)
    m(0x9d,0x1800)
    c.emit(0xb7,0x20,0xd7,0x24)
    require(0xf0,"check_word")
    m(0x9d,0x1802)
    c.emit(0xfa,0xe8,0xe8,0xe6,0x74)
    c.jump("loop")
    c.label("consumed")
    c.long(0xaf,0x41040a)
    # Keep the continuation word in Y across the STOP check and retire.
    if compact:c.emit(0xa8,0xe2,0x20)
    else:c.emit(0x85,0x78,0xe2,0x20)
    live("retire_live")
    c.store(0x606a,1)
    if compact:c.emit(0xc2,0x20,0x98)
    else:c.emit(0xc2,0x20,0xa5,0x78)
    c.branch(0xf0,"sealed")
    if prefixes:
        c.emit(0xe2,0x20)
        c.label("more")
        serve()
        live("more_live")
        m(0xad,0x6069)
        c.branch(0xf0,"more")
        c.emit(0xc2,0x20)
    else:
        c.emit(0xa5,0x74)
        m(0xc9,128)
        require(0xf0,"more")
    c.jump("chunk")
    c.label("sealed")
    if overlap:
        c.emit(0xe2,0x20)
        serve(True)
        c.emit(0xc2,0x20)
    if runtime:
        commands.build(c,require,live,runtime)
    elif echo_registers:
        # The side DMA routine uses only A and preserves 16-bit X/Y.
        # No bus echo until both the beam and sticky STOP have been checked.
        c.emit(0xa6,0x46,0xa4,0x48)
    c.emit(0xa5,0x74)
    if permit:c.emit(0x38)  # SEC denies reuse when there is no map DMA.
    c.branch(0xf0,"no_map")
    if echo_registers:
        c.emit(0x0a,0x0a)
        m(0x8d,0x4305)
    if not fixed_map:word(0x4300,0x1604)
    word(0x4302,0x1800)
    if not echo_registers:
        c.emit(0xa5,0x74,0x0a,0x0a)
        m(0x8d,0x4305)
    c.emit(0xe2,0x20)
    if not fixed_map:c.store(0x4304,0x7e)
    window("map_blank",253)
    # Carry clear only on lines 225..226. LDA, STA, SEP and JSL
    # preserve it. No IRQ/NMI in the measurement ROM.
    if permit:c.emit(0xc9,227)
    live("map_live")
    c.store(0x420b,1)
    c.label("no_map")
    if runtime:
        commands.send(c,live,window,runtime)
    else:
        c.emit(0xe2,0x20,0x22,0,0x28,0x7e)
        if reuse_pair:c.branch(0xb0,"pair_admitted")
    window("public",246)
    if reuse_pair:c.label("pair_admitted")
    live("display_live")
    c.emit(0xa5,0x4d)
    m(0x8d,0x2107)
    if echo_registers:
        m(0x8e,0x6070)
        m(0x8c,0x6072)
    else:
        c.emit(0xc2,0x20,0xa5,0x46)
        m(0x8d,0x6070)
        c.emit(0xa5,0x48)
        m(0x8d,0x6072)
        c.emit(0xe2,0x20)
    c.store(0x6062,1)
    c.emit(0xc2,0x20,0xa6,0x4f,0xa5,0x46)
    m(0x9d,0x52)
    if runtime:c.emit(0xa5,commands.COUNT,0x85,commands.PRIOR)
    c.emit(0xe2,0x20)
    c.jump("frame")
    c.label("reject")
    c.emit(0xe2,0x20)
    c.store(0x606b,1)
    if recovery is None:
        c.emit(0xdb)
    else:
        recovery.handoff(c)
    if overlap:
        c.label("scroll1228")
        service(c,require)
        if runtime=="double":commands.stage(c)
        c.emit(0xe6,0x94,0x60)
    binary = snes.rom(True)[0]
    code = c.finish()
    if recovery is None:
        binary[:len(code)] = code
    else:
        binary=recovery.link(base,code)
    return binary,c.labels["frame"]
