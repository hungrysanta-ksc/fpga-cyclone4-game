# SPDX-License-Identifier: MIT
"""Extend MN4 with a short TxSROM. Preserve previous NROM and MMC3 BEGIN encodings."""
from prepare_boards1311 import edit, PROBES
from pathlib import Path
import shutil, sys
ORIG=PROBES/'nes-window1365/trial04/mn4'
OUT=PROBES/'nes-window1424'
def board(dst):
    b=dst/'mn4'
    shutil.copytree(ORIG,b)
    # 0x4e/4f means both short PRG and TxSROM. A17 of the bank
    # selects CIRAM as before. Do not present it to the 128 KiB CHR ROM.
    edit(b/'nes_rom_spi.sv',("m4_small ? 8'h97 : mt_small ? 8'h9e","mt_small ? 8'h9e : m4_small ? 8'h97"),
         ("(arg[2] && |arg[4:3])","(arg[2] && arg[4])"))
    edit(b/'nes_probe.sv',(".chr_mask(20'h3ffff)",".chr_mask({2'b0,!(m4_small && mt_small),17'h1ffff})"))
    edit(b/'cart_nrom.sv',(" & 22'h03ffff"," & {2'd0,chr_mask}",2))
    edit(b/'nes_spi_boot.sv',('nes_rom_boot boot(', 'nes_rom_boot boot(.mt_small(mt_small),'),
         ('content_lifetime(', 'content_lifetime(.mt_small(mt_small),'))
    total="(m4_small ? 20'h60000 : 20'h80000)"
    for f in ('nes_rom_loader.sv','nes_source_epoch207.sv'):
        edit(b/f,('input wire nrom,m4_small,','input wire mt_small,nrom,m4_small,'),
             (total,"(m4_small ? (mt_small ? 20'h40000 : 20'h60000) : 20'h80000)"))
    edit(b/'nes_rom_loader.sv',("loaded_bytes[19:17]=={2'b01,!m4_small}", "loaded_bytes[19:17]==(m4_small && mt_small ? 3'd1 : {2'b01,!m4_small})"))
    edit(b/'nes_rom_boot.sv',('input wire nrom,m4_small,','input wire mt_small,nrom,m4_small,'),
         ('!(m4_small && &check_address[18:17])','!(m4_small && check_address[18] && (mt_small || check_address[17]))'),
         ('nes_rom_loader loader(', 'nes_rom_loader loader(.mt_small(mt_small),'))
    # count_update already proves exactly one of clear, begin or advance.
    # Advance only happens on RELEASE without STOP. Only BEGIN can preload.
    edit(b/'nes_rom_loader.sv',
         ('wire count_increment_data=!active_reset && phase[RELEASE] && !stop;',
          'wire count_increment_data=phase[RELEASE] && !stop;'),
         ('(count_begin && load_chr32 && !active_reset) ? total : 0;',
          '(accepted_load_begin && load_chr32 && !active_reset) ? total : 0;'))
    # The tile fetcher must see the same masked CHR byte address as the PPU.
    edit(b/'nes_live_joint.sv',('m4_small(m4_small && !nrom)','m4_small(m4_small && !nrom && !mt_small)'))
def monitor(dst):
    # Same two-stage diagnostic monitor as AXD. No change to bus control.
    from unittest.mock import patch
    import prepare_fps1416 as old
    with patch.multiple(old,TREE='mn4',RTL=OUT/'mn02',DIAG=OUT/'mnstatus',FINAL=dst):
        old.final()
        old.sync(dst)
    edit(dst/'mn4/fitter-guidance.sdc',('|drive_sync[0]','|disable_sync[0]'))
def stage(dst):
    # Register the checked address in its physical lane layout, as for AXD.
    # No extra request is accepted during the one-cycle dispatch.
    shutil.copytree(OUT/'mn03/mn4',dst/'mn4')
    edit(dst/'mn4/nes_rom_boot.sv',
        ('assign check_ready=check_active && raw_check_ready;', '''reg pending_check;
 reg [21:0] checked_addr;
 always @(posedge mem_clk or posedge reset)
  if(reset)pending_check<=0;
  else pending_check<=check_request && check_ready && address_valid;
 always @(posedge mem_clk)
  if(check_request)checked_addr<=layout(physical_check_address);
 assign check_ready=check_active && raw_check_ready && !pending_check;'''),
        ('!check_enable || !raw_check_ready || !address_valid','!check_enable || pending_check || !raw_check_ready || !address_valid'),
        ('.check_request(check_request && address_valid && !check_failed)', '.check_request(pending_check && check_active)'),
        ('.check_address(layout(physical_check_address))', '.check_address(checked_addr)'))
if __name__=='__main__':
    {'mn02':board,'mn03':monitor,'mn04':stage}[sys.argv[1]](OUT/sys.argv[1])
