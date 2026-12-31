# SPDX-License-Identifier: MIT
"""Reuse verified capture and reader policies on top of 1470."""
from play_fps1470 import OUT as BASE, REPO
from rtl_fps1470 import REVIEW
from prepare_boards1311 import edit
from shutil import copytree
from unittest.mock import patch
import sai_cart1425
import json,sys

OUT=BASE.parent/'nes-window1471'
REMAIN=[k for k,v in json.loads((REVIEW/'review.json').read_bytes()).items() if v['source']=='absent']


def sh2():
    dst=OUT/'active/sh2u'
    copytree(BASE/'sh2u/fit/inputs',dst,dirs_exist_ok=True)
    cart=(dst/'cart_nrom.sv').read_text()
    assert all(t in cart for t in ("flags(32'd165)", "25'h380000|{14'd0,prg_ain[10:0]}", "vc ? (22'h3a0000|", "assign vram_ce = chr_ain[13] && !four_screen_mirroring;", "four_screen_mirroring = flags[16]"))
    ref=BASE/'carry/v47'
    v='rtl/nes.v'
    start='// Qualified only for this fixed NTSC/MMC3 wrapper.'
    text=(dst/v).read_text()
    assert '!dma_aout_enable && !apu_dma_request' in text
    src=(ref/v).read_text()
    edit(dst/v,(start,'// SH2U uses local CIRAM. Keep ROM demand, prefetch, CPU and DMA exclusions.'),
         ('assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
          src[src.index('wire nt_room1470'):src.index(' !reset_noSS',src.index('wire nt_room1470'))].rstrip()),
         (' cpu_rnw && cpu_addr[15];',' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    edit(dst/'nes_rom_service.sv',('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
          "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || cpumem_addr[21:18]==4'he);"))
    edit(dst/'nes_native_arbiter165.sv',('NTSC/MMC3 vblank CPU-cache-hit slot','NTSC CIRAM or vblank slot with CPU hit or local RAM'))


def vrc():
    with patch.multiple(sai_cart1425,BASE=BASE/'select2/vrc6',OUT=OUT):
        p=sai_cart1425.prepare('phase')
    p.rename(OUT/'active/vrc6')


def retime(k,source='active',dest='timed'):
    assert k in ('vrc6','sh2u')
    tree=OUT/dest/k
    copytree(OUT/source/k,tree)
    if k=='vrc6':
        f=tree/'nes_source_epoch207.sv'
        ref=(BASE/'ex5/fit/inputs'/f.name).read_text()
        def match(t):return t.replace("[20:0] loaded_bytes","[19:0] loaded_bytes").replace("21'h140000","20'h60000")
        assert f.read_text()==match(ref)
        f.write_bytes(match((BASE/'epoch/ex5'/f.name).read_text()).encode())
    if k=='sh2u':
        f=tree/'nes_rom_spi.sv'
        assert "if(pending && pending_command==4'h7)check_request_tag<=check_next;" in f.read_text()
        edit(f,('assign check_address=check_next;', """// Address is consumed only with check_request, registered with this tag.
 assign check_address=check_request_tag;"""))


def flash(source='active',target='hit'):
    root=OUT/target/'vrc6'
    copytree(OUT/source/'vrc6',root)
    edit(root/'nes_source_epoch207.sv',
         ('reg [31:0] serial,gray;reg exhausted;', 'reg [31:0] serial,gray;reg exhausted,at_limit;'),
         ('serial<=0;exhausted<=0;', 'serial<=0;exhausted<=0;at_limit<=0;'),
         ("if(serial==32'hffffffff)exhausted<=1;", "if(at_limit)exhausted<=1;"),
         ('else begin serial<=next_serial;end', "else begin serial<=next_serial;at_limit<=serial==32'hfffffffe;end"))
    edit(root/'nes_live_joint.sv',('reg [2:0] same;', 'reg [1:0] same;'),
         ('Distances 5..8','Distances 4..8'),('delta>=5 && delta<=11','delta>=4 && delta<=12'))


if __name__=='__main__':
    (OUT/'active').mkdir(parents=True,exist_ok=True)
    for k in sys.argv[1:]:
        if k=='flash':flash()
        elif k.startswith('timed-'):retime(k[6:])
        elif k=='sh2u':sh2()
        elif k=='vrc6':vrc()
        elif k in REMAIN:
            root=OUT/'active'/k
            copytree(REVIEW/k/'board',root)
            if k=='gim':
                f=root/'nes_rom_spi.sv'
                assert 'if(reset)begin ours<=0;' in f.read_text()
                edit(f,('assign spi_selected=!reset && !SPI_SS && ours;', 'assign spi_selected=!SPI_SS && ours;'))
        else:raise ValueError(k)
