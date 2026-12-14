# SPDX-License-Identifier: MIT
"""Static 65816 ROM. Only non-executable words cross the test aperture."""
PORT=0x428000
COUNT,END,OAM,XBASE,SCROLL,PRIOR=0xa0,0xa2,0xa4,0xa6,0xa8,0xaa
ADDR,SIZE=0x1c00,0x1c40
TABLE=0x1400


def setup(c):
    # Dedicated direct HDMA channel 2, mode 3, BG1HOFS/BG1VOFS.
    c.emit(0xc2,0x20)
    for reg,value in ((0x4320,0x0d03),(0x4322,TABLE),(PRIOR,0)):
        c.absolute(0xa9,value)
        c.absolute(0x8d,reg)
    c.emit(0xe2,0x20)
    c.store(0x4324,0x7e)


POINTER=0xae


def stage(c):
    # The queue sequence is advanced after the checked receipt. Select
    # a different WRAM table on every frame, starting opposite bank 0.
    m=c.absolute
    c.emit(0xda,0xc2,0x20,0xa5,0x90)
    m(0x29,1)
    c.emit(0x0a,0x0a,0x0a,0x0a,0x0a)
    m(0x09,TABLE)
    c.emit(0xaa,0x85,POINTER)
    for i in range(0,20,2):
        m(0xad,0x1010+i)
        m(0x9d,i)
    c.emit(0xe2,0x20)
    m(0xad,0x1024)
    m(0x9d,20)
    c.emit(0xfa)


def build(c,require,live,mode):
    # Entry A16. Only accept after both the map seal and tile supply.
    m=c.absolute
    c.emit(0xe2,0x20)
    c.label("list_ready")
    live("list_live")
    m(0xad,0x606e)
    c.branch(0xf0,"list_ready")
    c.emit(0xc2,0x20)
    def checked(offset,label):
        c.long(0xaf,PORT+offset)
        c.long(0xcf,PORT+128+offset)
        require(0xf0,"mirror_"+label)
    checked(0,"id")
    c.emit(0xc5,0x46)
    require(0xf0,"list_id")
    checked(2,"count")
    m(0xc9,0)
    require(0xd0,"nonempty")
    m(0xc9,33)
    require(0x90,"tiles_bound")
    c.emit(0x0a,0x85,END)
    checked(4,"scroll")
    c.emit(0x85,SCROLL)
    if mode=="double":
        # Reject a sequence that would address the active table.
        c.emit(0xa5,0x48,0x0a,0x0a,0x0a,0x0a,0x0a)
        m(0x09,TABLE)
        c.emit(0xc5,POINTER)
        require(0xf0,"inactive")
        c.emit(0xaa,0xa5,SCROLL)
        m(0x9d,1)
        m(0x9d,6)
    checked(6,"objects")
    m(0xc9,33)
    require(0x90,"oam_bound")
    # Clear trailing objects from the previous display. First warm
    # generation also imports the acknowledged cold length.
    c.emit(0x85,COUNT)
    checked(8,"old")
    m(0xc9,33)
    require(0x90,"old_bound")
    c.emit(0xa4,PRIOR)
    c.branch(0xf0,"cold_length")
    c.emit(0xc5,PRIOR)
    require(0xf0,"old_length")
    c.label("cold_length")
    c.emit(0xc5,COUNT)
    c.branch(0xb0,"use_previous")
    c.emit(0xa5,COUNT)
    c.label("use_previous")
    m(0xc9,0)
    require(0xd0,"nonzero_oam")
    c.emit(0x0a,0x0a,0x85,OAM)
    # Map base is $4000 or $6000 words, tile base $0000 or $2000.
    c.emit(0xa5,0x4c)
    m(0x29,0x2000)
    c.emit(0x85,XBASE)
    m(0xa2,0)
    m(0xa0,0)
    c.label("slot")
    c.long(0xbf,PORT+10)
    c.long(0xdf,PORT+138)
    require(0xf0,"slot_agrees")
    # BG 0..255 and OBJ 0..127. Reject malformed low alignment bits
    # and any attempt to cross the target bank.
    start=0xac
    c.emit(0x85,start)
    m(0xc9,0x1000)
    c.branch(0x90,"bg_slot")
    m(0x29,0xf01f)
    m(0xc9,0x9001)
    require(0xf0,"obj_shape")
    c.emit(0xa5,start)
    c.branch(0x80,"valid_slot")
    c.label("bg_slot")
    m(0x89,15)
    require(0xf0,"bg_shape")
    c.label("valid_slot")
    c.emit(0x4a,0x05,XBASE)
    m(0x99,ADDR)
    c.emit(0xa5,start)
    c.branch(0x30,"obj_run")
    # A holds the next key. Extend only within the current region,
    # in source order, comparing both independently supplied keys.
    for kind,size,limit in (("bg",16,0x1000),("obj",32,0xa001)):
        c.label(kind+"_run")
        c.emit(0x18)
        m(0x69,size)
        c.emit(0xe8,0xe8,0xe4,END)
        c.branch(0xf0,"finish_run")
        m(0xc9,limit)
        c.branch(0xb0,"finish_run")
        c.long(0xdf,PORT+10)
        c.branch(0xd0,"finish_run")
        c.long(0xdf,PORT+138)
        require(0xf0,kind+"_agrees")
        c.branch(0x80,kind+"_run")
    c.label("finish_run")
    c.emit(0x38,0xe5,start)
    m(0x99,SIZE)
    c.emit(0xc8,0xc8,0xe4,END)
    c.branch(0xf0,"runs_ready")
    c.jump("slot")
    c.label("runs_ready")
    c.emit(0x84,END)


def send(c,live,window,mode):
    # Channel 4 is primed by queue service. Its A address advances
    # sequentially through the individual BG/OBJ tiles into the OAM.
    m=c.absolute
    m(0xa2,0)
    c.label("next_dma")
    c.emit(0xc2,0x20)
    m(0xbd,ADDR);m(0x8d,0x2116)
    m(0xbd,SIZE);m(0x8d,0x4345)
    c.emit(0xe2,0x20)
    live("tile_dma_live")
    c.store(0x420b,16)
    c.emit(0xe8,0xe8,0xe4,END)
    c.branch(0xd0,"next_dma")
    # Recheck the beam before visible OAM writes.
    window("oam_window",243)
    c.emit(0xc2,0x20)
    m(0xa9,0x0400);m(0x8d,0x4340)
    m(0x9c,0x2102)
    c.emit(0xa5,OAM);m(0x8d,0x4345)
    c.emit(0xe2,0x20)
    live("list_oam_live")
    c.store(0x420b,16)
    if mode=="double":
        live("arm_hdma")
        c.emit(0xc2,0x20,0xa5,POINTER)
        m(0x8d,0x4322)
        c.emit(0xe2,0x20)
        c.store(0x420c,4)
    if mode=="hdma":
        # During VBlank only, replace the two changing X words in the
        # verified previous scroll table. Never modify an active table.
        live("scroll_live")
        c.emit(0xc2,0x20)
        for i in range(1,21,2):
            if i==1:
                c.emit(0xa5,SCROLL)
            else:
                m(0xad,0x1010+i)
            m(0x8d,TABLE+i)
        c.emit(0xa5,SCROLL)
        m(0x8d,TABLE+6)
        c.emit(0xe2,0x20)
        m(0xad,0x1010);m(0x8d,TABLE)
        c.store(0x420c,4)
    c.emit(0xa6,0x46,0xa4,0x48)
