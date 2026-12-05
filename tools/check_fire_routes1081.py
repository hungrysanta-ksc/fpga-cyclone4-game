"""Cross-check SH2 live/plan/checkpoint address boundaries against MMC3_165."""
import argparse
import hashlib
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('probe', type=Path, nargs='?', default=Path(__file__).resolve().parents[2] / 'probes/nes-fire1081')
parser.add_argument('--fit-name', default='fit-mux', help='Quartus report directory in the probe.')
parser.add_argument('--compiler-inputs', type=Path, help='Directory passed to Quartus when routing this board.')
parser.add_argument('--out', type=Path)
args = parser.parse_args()
root = args.probe
working = root / 'board'
routed = root / args.fit_name
log = (routed / 'compile.log').read_text(errors='replace')
compiled = args.compiler_inputs
if compiled is None:
    match = re.search(r'File: ([^\n]+?)/nes_rom_service.sv Line:', log)
    if match and Path(match[1]).is_dir():
        compiled = Path(match[1])
names = ('cart_nrom.sv', 'rtl/nes.v', 'nes_live_joint.sv', 'nes_native_planes165.sv',
         'nes_tile205.sv', 'nes_source_tile192.sv', 'nes_chr_snapshot.sv',
         'nes_checkpoint_memory.sv', 'nes_rom_service.sv')
source = {}
digests = {}
for name in names:
    data = (working / name).read_bytes()
    if compiled is not None:
        assert data == (compiled / name).read_bytes(), name
    digests[name] = hashlib.sha256(data).hexdigest()
    source[name] = data.decode()

def literal(name, pattern):
    return int(re.search(pattern, source[name])[1], 16)

def has(name, *fragments):
    for fragment in fragments:
        assert fragment in source[name], (name, fragment)

cart = 'cart_nrom.sv'
has(cart, 'assign chr_aout={4\'h8,chr_ram_cs,live_page[6:2],chr_ain[11:0]}',
    'chr_ain[12] ? high_page : low_page', 'sh2_latch[1] ? chr_bank_4 : chr_bank_2',
    'sh2_latch[0] ? chr_bank_1 : chr_bank_0',
    'assign chr_ram_cs=(live_page==0)', 'assign chr_allow=chr_ram_cs;',
    "assign chr_aout = vc ? (22'h3a0000|{11'd0,va,chr_ain_orig[9:0]}) : mc;")
has('rtl/nes.v', 'assign ppumem_addr  = chr_linaddr;',
    'assign ppumem_write = chr_write && (chr_allow || vram_ce);')
service = 'nes_rom_service.sv'
lo = literal(service, r"wire ppu_rom=ppumem_addr>=22'h([0-9a-f]+)")
hi = literal(service, r'wire ppu_rom=.*?ppumem_addr<22\x27h([0-9a-f]+)')
hint_hi = literal(service, r"ppu_prefetch_address<22'h([0-9a-f]+)")
live = literal('nes_live_joint.sv', r"memory_ready && \(ppumem_addr\[21:12\]==10'h([0-9a-f]+)")
ram = literal('nes_checkpoint_memory.sv', r"CHR_RAM!=0 && ppumem_addr\[21:12\]==10'h([0-9a-f]+)")
state_ram = literal('nes_checkpoint_memory.sv', r"state_address\[24:12\]==13'h([0-9a-f]+)")
has('nes_checkpoint_memory.sv', '(!reset && init_done && !paused && live_sel[i] && live_write[i])',
    'live_sel[CHR]?q[CHR]:external_ppu_data', '(service && state_write)')
has('nes_native_planes165.sv', 'physical_address[17:4]', 'physical_address[17],', 'physical_address[16:4]')
has('nes_tile205.sv', 'assign mem_address={source_tag,index[0],source_row};')
tile = 'nes_source_tile192.sv'
bank = literal(tile, r"ram_selected=\(chr_addr\[17:12\]==6'h([0-9a-f]+)")
has(tile, 'assign chr_req=request && ram_selected;', '.fill_request(request && !ram_selected)',
    ".fill_address({4'h8,chr_addr})", 'chr_reply_addr != chr_addr || chr_reply_gen != chr_gen')
snap = literal('nes_live_joint.sv',r"nes_mixed_snapshot1067 #\(\.WIDTH\(12\),\.BASE\(18'h([0-9a-f]+)")
has('nes_chr_snapshot.sv', 'read_gen==owner && read_addr[17:WIDTH]==(BASE>>WIDTH)',
    'assign reply_addr = BASE | prior;', 'held && retire && retire_gen==owner')
assert lo == 0x200000 and hi == hint_hi and state_ram == 0x200
for raw in range(256):
    for offset in range(4096):
        phy = 0x200000 | ((raw == 0) << 17) | (((raw >> 2) & 31) << 12) | offset
        reference = 0x220000 + offset if raw == 0 else 0x200000 + (((raw >> 2) * 4096 + offset) % 131072)
        assert phy == reference
        assert (lo <= phy < hi) == (raw != 0)
        assert (phy >> 12 == live) == (phy >> 12 == ram) == (raw == 0)
        tag = (phy >> 4) & 0x3fff
        read = (tag << 4) | ((phy >> 3) & 1) << 3 | (phy & 7)
        assert ((read >> 12) == bank) == (raw == 0)
        if raw == 0:
            assert (read >> 12) == (snap >> 12) and read == (snap | offset)
            assert ((state_ram << 12) | offset) == 0x200000 + offset
        else:
            assert (0x200000 | read) == phy
for outside in (0x1fffff, 0x221000, 0x23ffff, 0x3a0000, 0x3a07ff):
    assert not (lo <= outside < hi or (outside >> 12) == ram)
result = {'passed': True, 'shared_synthesis_source_files': len(names) if compiled else None,
          'source_sha256': digests, 'source_vectors': 256*4096,
          'rom_bytes': hi-lo, 'ram_bytes': 4096, 'live_ram_base': hex(live << 12),
          'snapshot_base': hex(snap), 'state_ram_base': hex(state_ram << 12),
          'rbf_sha256': hashlib.sha256((routed / 'board.rbf').read_bytes()).hexdigest()}
encoded = json.dumps(result, indent=2) + '\n'
if args.out:
    args.out.write_text(encoded, encoding='utf-8')
else:
    print(encoded, end='')
