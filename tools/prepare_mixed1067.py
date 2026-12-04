"""Specialize cartridge pins and checkpoint RAM for the next four board layouts."""
from prepare_nes_kirby1023 import edit
from probe_mixed1067 import OUT

BASE = OUT.parent / "nes-pair1054/board-ram"
ZELDA = OUT.parent / "nes-mmc1-1065/board-zelda"


def prepare(mapper):
    target = OUT / f"pins-{mapper}"
    target.mkdir(parents=True, exist_ok=True)
    if mapper == 1:
        # SNROM CPU A17 is not connected on a 128 KiB PCB.
        (target/"cart_nrom.sv").write_bytes((ZELDA/"cart_nrom.sv").read_bytes())
        edit(target, "cart_nrom.sv", ("{7'd0,prg}", "{8'd0,prg[16:0]}"))
        return
    if mapper not in (4,191,192):
        raise ValueError(mapper)

    def uint(n):
        return f"22'h{n:06x}"

    # Reserve the selected physical pages in the renderer's 14-bit tag space.
    # ROM can never resolve to these pages on either mixed board.
    ram_start, ram_size = {191:(128*1024,2048),192:(8*1024,4096),4:(0,0)}[mapper]
    rom_mask = (256 if mapper==192 else 128)*1024-1
    p = target/"cart_nrom.sv"
    p.write_bytes((BASE/"cart_nrom.sv").read_bytes())
    edit(target, p.name, (".flags(flags[31:0])",f".flags(32'd{mapper | (0x4000 if mapper==4 else 0)})"))
    # Match the reference's deterministic power-on bank order. The games
    # can display untouched slots before their first full bank initialization.
    edit(target,p.name,("{chr_bank_0, chr_bank_1} <= 0;", "{chr_bank_0, chr_bank_1} <= 16'h0001;"),
         ("{chr_bank_2, chr_bank_3, chr_bank_4, chr_bank_5} <= 0;",
          "{chr_bank_2, chr_bank_3, chr_bank_4, chr_bank_5} <= 32'h04050607;"),
         ("{prg_bank_0, prg_bank_1} <= 0;", "{prg_bank_0, prg_bank_1} <= 16'h0001;"))
    base = 0x200000
    rom = uint(base)
    mask = uint(rom_mask)
    ram = uint(base+ram_start)
    small_mask = uint(max(0,ram_size-1))
    if mapper == 4:
        preview = f"{rom} | (game148_chr_offset & {mask})"
        live = f"({rom} | (mc & {mask}))"
    else:
        select = "game148_chr_offset[17]" if mapper==191 else "game148_chr_offset[17:12]==6'd2"
        preview = f"({select}) ? ({ram} | (game148_chr_offset & {small_mask})) : ({rom} | (game148_chr_offset & {mask}))"
        live = f"(ca ? ({ram} | (mc & {small_mask})) : ({rom} | (mc & {mask})))"
        mem=target/"nes_checkpoint_memory.sv"
        mem.write_bytes((BASE/mem.name).read_bytes())
        width = (ram_size-1).bit_length()
        edit(target,mem.name,
             ("ppumem_addr[21:13]==9'h100", f"ppumem_addr[21:{width}]=={22-width}'h{(base+ram_start)>>width:x}"),
             ("state_address[24:13]==12'h100", f"state_address[24:{width}]=={25-width}'h{base>>width:x}"),
             ("(i==CPU || i==NT)?11:13", f"(i==CPU || i==NT)?11:((i==CHR)?{width}:13)"),
             ("reg [7:0] mem[0:8191]", "reg [7:0] mem[0:(1<<WIDTH)-1]"),
             ("mem[chr_scan_address]", "mem[chr_scan_address[WIDTH-1:0]]"),
             (".widthad_a(13),.widthad_b(13)", ".widthad_a(WIDTH),.widthad_b(WIDTH)"),
             (".numwords_a(8192),.numwords_b(8192)", ".numwords_a(1<<WIDTH),.numwords_b(1<<WIDTH)"),
             (".address_b(chr_scan_address)", ".address_b(chr_scan_address[WIDTH-1:0])"),
             ("(WIDTH==13 || scrub<2048)", "(scrub<(1<<WIDTH))"))
    edit(target,p.name,("22'h200000 | ({3'd0,game148_chr_offset} & {2'd0,chr_mask})",preview),
         ("(22'h200000|(mc & {2'b0,chr_mask}))",live),
         ("(mp[20:0] & prg_mask)",f"(mp[20:0] & 21'h{(128 if mapper==4 else 512)*1024-1:x})"))


if __name__=="__main__":
    for mapper in (191,192,4,1):
        prepare(mapper)
