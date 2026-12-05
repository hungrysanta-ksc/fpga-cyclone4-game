"""Replay the granted read, preserving the physical paired-byte layout."""
from prepare_cart1120 import OUT, PRIOR, rom
from test_cart1091 import simulate

def fixture(s):
    # The recorded dot has no simultaneous CPU read. Use the first of
    # the three CPU/PPU alignments. Exercise both physical clock phases.
    a=s.index('  if(!CPU)begin\n    // The logged')
    b=s.index('  if(!CPU)force core.core.chr_read',a)
    s=s[:a]+"""  core.core.div_cpu=1;core.core.div_ppu=1;
  force core.core.ppu.is_rendering_d=1;force core.core.ppu.sprite_load_en=0;
""" + s[b:]
    for old,new in [
        ("e701400ffe2007ff","e201481520240a90"),("2007ff","240a90"),
        ("14'h07ff","14'h1a90"),("265:318","265:102"),("90:12","90:152"),
        ("pattern['h7ff]","pattern['h40a90]"),
        ("pattern[0:131071]","pattern[0:524287]"),("p[16:4]","p[18:4]"),
        ("[21:18]==8","[21:20]==2'b10 "),
        ("nes_rom_early service(","wire [7:0] high; nes_rom_early service(.chr_plane1(high),"),
        ("reader(","reader(.bg_word(high),"),
        ("if(!CPU && (!cpu_ok || !cs))","if(cs)"),
        # The forced read stays asserted even after the first fault.
        ("stalls++;","if(!failed)stalls++;"),
        ("force service.rom_response_address=22'h1234","force service.rom_response_address=22'h200a90"),
        ("core.core.cart_hold","core.core.sprite_wait") if 'core.core.cart_hold' in s else ('assign hold=0;', 'assign hold=core.core.sprite_wait;')
    ]:
        assert old in s,old
        s=s.replace(old,new)
    return s.replace(', .cart_byte_ready(CPU?cpu_ok:(ppu_ok || bad))','').replace('.rom_ppu_address_valid(av)',"""
      .rom_ppu_address_valid(av),.cart_ppu_ready(ppu_ok),.cart_cpu_ready(cpu_ok),
      .request_pause(0),.request_load(0),.request_save(0),.state_rdata(0),.stream_read(0),.stream_done(0)""")

def edge():
    for fix,src in enumerate((PRIOR,OUT)):
        simulate('deja',fix,board_path=src/'m12',output=OUT,fixture=fixture,
                 log_name='edge',cartridge=rom('deja').read_bytes())
