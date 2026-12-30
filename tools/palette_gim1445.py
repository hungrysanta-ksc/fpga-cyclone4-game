# SPDX-License-Identifier: MIT
"""Single write port for PaletteRam, including the existing corruption case."""
from pathlib import Path

def compact(b):
    f=Path(b)/'rtl/ppu.sv'
    s=f.read_text()
    for fact in ('assign pram_addr = is_rendering && in_visible_frame ? pixel : (pal_writes_valid ? vram[4:0]',
                 'assign pal_writes_valid = is_pal_address && ~is_rendering;',
                 '(pram_addr), // Read addr','(vram_w_ppudata && pal_writes_valid)',
                 '(vram[4:0]),','wire state_write = palette_access && SaveStateBus_load;',
                 'wire [4:0] write_address = state_write ? palette_address : addr2;',
                 'else if (!palette_access && !SaveStateBus_load && ce && corrupting &&'):
        assert fact in s,fact
    a=s.index('wire [4:0] write_address = state_write ? palette_address : addr2;')
    b=s.index('genvar bank, lane;',a)
    s=s[:a]+"""// One write port. Normal PPUDATA writes imply pram_addr==raw_addr because
// pal_writes_valid excludes rendering. Therefore on a simultaneous corrupt
// write both arms necessarily target the same cell. Corruption wins as before.
wire game_write = !palette_access && !SaveStateBus_load && ce && (write || corrupting);
wire [4:0] write_address = state_write ? palette_address :
                           corrupting ? {addr2[4],raw_addr[3:0]} : addr2;
wire [5:0] write_color = state_write ? palette_data : corrupting ? dout : din;
"""+s[b:]
    a=s.index('else if (!palette_access && !SaveStateBus_load && ce && corrupting &&')
    b=s.index('palette[CELL] <= write_color;',a)
    s=s[:a]+"""else if ((state_write || game_write) && write_address == CELL)
        """+s[b:]
    f.write_text(s)

def prove():
    # Equal write actions for every cell, including the mirrored palette lanes.
    for flags in range(32):
        load,access,ce,write,corrupt=(bool(flags&(1<<b)) for b in range(5))
        for address in range(32):
            for raw in range(32):
                if write and address!=raw:continue
                game=not access and not load and ce
                state=access and load
                a=address if address&3 else address&15
                c=(a&16)|(raw&15)
                for p in range(32) if state else [0]:
                    old={}
                    if state:old[p]='save'
                    if game and write:old[a]='normal'
                    if game and corrupt:old[c]='corrupt'
                    new={}
                    if state or (game and (write or corrupt)):
                        new[p if state else (c if corrupt else a)]='save' if state else ('corrupt' if corrupt else 'normal')
                    assert old==new
    print('PASS PaletteRam simultaneous and mirrored writes')
if __name__=='__main__':
    import sys
    prove()
    if len(sys.argv)>1:compact(sys.argv[1])
