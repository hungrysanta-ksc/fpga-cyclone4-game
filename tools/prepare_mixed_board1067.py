"""Connect the mixed MMC3 bus, immutable PSRAM tile reads and leased CHR RAM."""
from shutil import copytree, copyfile
from prepare_mixed1067 import BASE, OUT, prepare
from prepare_nes_kirby1023 import edit


def board(mapper):
    if mapper not in (191,192):
        raise ValueError(mapper)
    prepare(mapper)
    dest = OUT/f"board-{mapper}"
    copytree(BASE,dest,dirs_exist_ok=True)
    for path in (OUT/f"pins-{mapper}").iterdir():
        copyfile(path,dest/path.name)
    first,width,total,board_id = (0x20000,11,0xa0000,0x87) if mapper==191 else (0x2000,12,0xc0000,0x88)
    def is_ram(address, bits, physical=False):
        tag = (first+(0x200000 if physical else 0))>>width
        return f"({address}[{bits-1}:{width}]=={bits-width}'h{tag:x})"

    edit(dest,"nes_probe.sv",("64'h8004",f"64'h{0x8000+mapper:x}"),("20'h01fff","20'h3ffff"))
    for f in ("nes_rom_loader.sv","nes_rom_boot.sv","nes_source_epoch207.sv"):
        edit(dest,f,("20'h80000", f"20'h{total:x}"))
    edit(dest,"nes_rom_loader.sv",("12'h7ff",f"12'h{(total-1)>>8:x}"))
    edit(dest,"nes_rom_spi.sv",("snapshot<={8'h7d",f"snapshot<={{8'h{board_id:x}"))
    src=dest/"nes_rom_service.sv"
    copyfile(BASE.parent/"board-rom"/src.name,src)
    end=0x200000+(128*1024 if mapper==191 else 256*1024)
    for addr in ("ppumem_addr","ppu_prefetch_address"):
        edit(dest,src.name,(addr+"<22'h240000",addr+f"<22'h{end:x} && !"+is_ram(addr,22,True)))
    edit(dest,"nes_live_joint.sv",
        ("assign rom_ppu_valid=memory_ready && ppumem_addr[21:13]==9'h100;",
         "wire ppu_from_rom;\n assign rom_ppu_valid=ppu_from_rom || (memory_ready && "+is_ram("ppumem_addr",22,True)+");"),
        (".ppu_valid(),",".ppu_valid(ppu_from_rom),"))
    # A frozen RAM read returns the original address and generation to the tile engine.
    # The ROM aperture uses the same 14-bit tile tags and the existing CPU-priority arbiter.
    edit(dest,"nes_chr_snapshot.sv",("|read_addr[17:13]", "!"+is_ram("read_addr",18)))
    src=dest/"nes_source_tile192.sv"
    text=src.read_text()
    before=text.index(" assign mem_request=core_request;")
    after=text.index(" nes_tile205",before)
    text=text[:before]+""" wire request,cancel,rom_ready,rom_idle,rom_reply,rom_error;
 wire [21:0] rom_reply_address;
 wire [15:0] rom_reply_gen;
 wire [7:0] rom_byte;
 wire ram_selected=RAM_SELECT;
 assign chr_req=request && ram_selected;
 assign chr_cancel=cancel;
 nes_native_arbiter165 arbiter(
   .clk(clk),.reset(reset),.slot(qualified_slot),.core_safe(core_safe),
   .core_request(core_request),.core_address(core_address),.core_ready(core_ready),
   .core_response(core_response),.core_error(core_error),.core_response_address(core_response_address),.core_data(core_data),
   .fill_request(request && !ram_selected),.fill_abort(cancel || stop || !lease),
   .fill_address({4'h8,chr_addr}),.fill_generation(chr_gen),.fill_ready(rom_ready),.fill_idle(rom_idle),
   .fill_response(rom_reply),.fill_error(rom_error),.fill_response_address(rom_reply_address),
   .fill_response_generation(rom_reply_gen),.fill_data(rom_byte),.mem_ready(mem_ready),
   .mem_request(mem_request),.mem_address(mem_address),.mem_response(mem_response),.mem_error(mem_error),
   .mem_response_address(mem_response_address),.mem_data(mem_data),.fault(arbiter_fault));
""".replace("RAM_SELECT",is_ram("chr_addr",18))+text[after:]
    text=text.replace("wire ready_internal,tile_fault;", "wire ready_internal,tile_fault,arbiter_fault,rom_idle;").replace("cancel,rom_ready,rom_idle,rom_reply", "cancel,rom_ready,rom_reply")
    text=text.replace("assign fault=tile_fault","assign fault=arbiter_fault || tile_fault")
    text=text.replace("assign drained=chr_idle","assign drained=chr_idle && rom_idle")
    text=text.replace(".mem_idle(chr_idle),.mem_ready(chr_ready),.mem_request(chr_req),.mem_cancel(chr_cancel)",
       ".mem_idle(drained),.mem_ready(ram_selected ? chr_ready : rom_ready),.mem_request(request),.mem_cancel(cancel)")
    text=text.replace(".mem_response(chr_reply)",".mem_response(chr_reply || rom_reply)")
    text=text.replace(".mem_error(chr_error),.response_address(chr_reply_addr)",
       ".mem_error(chr_reply ? chr_error : (rom_error || rom_reply_address[21:18]!=4'h8)),.response_address(chr_reply ? chr_reply_addr : rom_reply_address[17:0])")
    text=text.replace(".response_generation(chr_reply_gen),.response_data(chr_q)",
       ".response_generation(chr_reply ? chr_reply_gen : rom_reply_gen),.response_data(chr_reply ? chr_q : rom_byte)")
    src.write_text(text)
    return dest


if __name__=="__main__":
    for mapper in (191,192):
        board(mapper)
