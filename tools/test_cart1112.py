"""Play from an actual post-start NMI, then SAVE/STOP/cold LOAD ExROM."""
import struct,sys
from prepare_cart1112 import OUT,ROOT,ARGS,rom
from zlib import crc32
from play_cart1102 import capture
from test_cart1102 import seed,run
import loader_cart1102 as spi
import probe_surom1085 as r

def reference():
    base=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    base=base.replace('local m=emu.memType','''local m=emu.memType
local history={}
emu.addMemoryCallback(function(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end,emu.callbackType.write,0x5000,0x5fff)''').replace(
        'out:write(png,table.concat(shots))','out:write("HISTORY",table.concat(history),png,table.concat(shots))')
    inputs=''' if frame>=5400 then emu.setInput({up=true},0);return end
 if frame<1120 then emu.setInput({start=frame>=960 and frame<966,down=frame>=1050 and frame<1056},0);return end
 if frame<4600 then
   local t=1120+(frame-1120)%900
   local function hit(n) return t>=n and t<n+5 end
   emu.setInput({a=t<1600 and t%43<6 or hit(1930) or hit(2040) or hit(2170),
     up=hit(1640) or hit(1690) or hit(1740),left=hit(1790),down=hit(1840)},0)
   return
 end
 local dq=@SU@'''
    saved=r.ROOT
    try:
        # Inspect the other legacy MMC5 geometry separately. Same pad script
        # as play1102, no overlay on CHR or PRG data.
        r.ROOT=OUT/'reference'
        f=r.ROOT/'tests/nes-functional/play1102.lua'
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(base)
        castle=next(p for p in rom('dream').parent.glob('*.nes') if crc32(p.read_bytes())==0x7cc9c669)
        capture('castle',2400,OUT=r.ROOT,rom=lambda _:castle)
        r.ROOT=OUT/'scanlines'
        f=r.ROOT/'tests/nes-functional/play1102.lua'
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(base.replace('history[#history+1]=string.pack("<I2I2B",frame,a,v)',
            '''if a==0x5105 and frame>=2350 then
 local s=emu.getState()
 history[#history+1]=string.pack("<I2I2I2B",frame,s["ppu.scanline"]+1,s["ppu.cycle"],v)
 end'''))
        capture('castle',2400,OUT=r.ROOT,rom=lambda _:castle)
        for name,frame in [('reference',5400),('following',5401)]:
            r.ROOT=OUT/name
            f=r.ROOT/'tests/nes-functional/play1102.lua'
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_text(base.replace(' local dq=@SU@',inputs))
            capture('dream',frame,OUT=r.ROOT,rom=rom)
    finally:r.ROOT=saved
    data=(OUT/'reference/dream.trace').read_bytes()
    (OUT/'dream.trace').write_bytes(data.split(b'HISTORY')[0]+b'\x89PNG'+data.split(b'\x89PNG',1)[1])

def scene(key,*,OUT=OUT,exram=None):
    state=seed(key,OUT=OUT)
    state[20]&=~8
    # 128 words of ExRAM replace the single placeholder at word 97.
    state[97*8:98*8]=bytes(1024) if exram is None else exram
    struct.pack_into('<Q',state,0,5570<<32)
    history=(OUT/'reference'/(key+'.trace')).read_bytes().rsplit(b'HISTORY',1)[1].split(b'\x89PNG')[0]
    regs={0x5100:3,0x5117:255}
    upper=last=0
    for _,a,v in struct.iter_unpack('<HHB',history):
        assert (exram is not None or not 0x5c00<=a<=0x5fff) and (a!=0x5113 or v==0)
        regs[a]=v
        if 0x5120<=a<=0x512b:
            shift=2*(a-0x5120)
            upper=(upper&~(3<<shift))|((regs.get(0x5130,0)&3)<<shift)
            last=(a>>3)&1
    def get(a):return regs.get(a,0)
    def pair(a):return get(a)&3
    state[264:296]=bytes(32)
    state[264]=pair(0x5100)|(pair(0x5102)<<2)|(pair(0x5103)<<4)|(pair(0x5104)<<6)
    state[265]=get(0x5105)
    state[266:270]=bytes(map(get,range(0x5114,0x5118)))
    if exram is not None:state[270:272]=bytes([get(0x5106),pair(0x5107)])
    state[272:284]=bytes(map(get,range(0x5120,0x512c)))
    state[284:288]=bytes([get(0x5205),get(0x5206),last*2+pair(0x5101)*4+pair(0x5104)*16+pair(0x5130)*64,get(0x5203)])
    struct.pack_into('<Q',state,288,(upper<<32)|(0x3fff<<12)|((get(0x5204)>>7)<<1))
    assert len(state)==22280
    return state

def gameplay(key='dream',*,scene=scene,ARGS=ARGS,OUT=OUT,name='ex5w'):
    run(key,seed=scene,exrom=True,**ARGS)
    board=OUT/name
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(spi.TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2657','2784').replace('2658','2785').replace('2659','2786')
    tb=tb.replace(' nes_checkpoint_spi #',''' wire state_push;
 wire [7:0] state_byte;
 always @(posedge clk)if(state_push)stream_write<={state_byte,stream_write[63:8]};
 nes_checkpoint_spi #''')
    spi.run('checkpoint',board,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=OUT,scene=key)
    for tool in ('vlib','vlog','vsim'):
        (OUT/f'checkpoint-{tool}.log').replace(OUT/f'{key}-checkpoint-{tool}.log')

def display(key='dream',*,OUT=OUT,name='ex5w',edition=1112):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('.rom_fault(', ".snapshot_conflict(1'b0),.rom_fault(")
    spi.run(f'replay-{edition}-'+key,OUT/name,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

if __name__=='__main__':
    for action in sys.argv[1:] or ['gameplay','display']:
        {'reference':reference,'gameplay':gameplay,'display':display}[action]()
