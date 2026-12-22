# SPDX-License-Identifier: MIT
"""Build a single FCG-1/2 image from the verified large 1144 input tree."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

REPO = Path(__file__).resolve().parents[1]
PROBES = REPO.parent / 'probes'
OUT = PROBES / 'nes-window1311'
BASE = PROBES / 'nes-window1310/tail09/sense/credit/front/row/literal/paced/merge/B03'
PLAN = json.loads((REPO / 'analysis/nes-board-plan1311.json').read_bytes())


def edit(path, *pairs):
    data = path.read_bytes()
    for before, after, *count in pairs:
        old = before.encode()
        if data.count(old) != (count[0] if count else 1):
            raise ValueError((path.name, before, data.count(old)))
        data = data.replace(old, after.encode())
    path.write_bytes(data)


def bind_geometry(b, family, initial, large, small, *, memory_only=False, selector_only=False,
                  shared_save_id=False):
    # Substitute only explicit template markers, including the legacy
    # large-board ID where the two SPI status snapshots used to be.
    # Some boards share a logical save ID across two memory sizes.
    ids=int(large,16),int(small,16)
    if not family.isidentifier() or int(initial,16) in ids or (ids[0]==ids[1])!=shared_save_id:
        raise ValueError('ambiguous geometry profile')

    def patch(path, *changes):
        def subst(text):
            if not isinstance(text,str):
                return text
            return (text.replace('@family@',family).replace('@large@',large)
                    .replace('@small@',small).replace('@initial@',initial))
        edit(path, *(tuple(map(subst,pair)) for pair in changes))

    patch(b/'nes_rom_spi.sv',
         ('output reg load_begin,load_chr32,','output reg @family@_small,load_begin,load_chr32,'),
         ('reg [7:0] pending_arg;', """reg [7:0] pending_arg;
 reg @family@_bound;
 wire [7:0] @family@_id=@family@_bound ? (@family@_small ? 8'h@small@ : 8'h@large@) : 8'h@initial@;"""),
         ("(arg!=2 && arg!=3)", "(@family@_bound || (arg & 8'hfa)!=8'h42)"),
         ("snapshot<={8'h@large@,", "snapshot<={@family@_id,", 2),
         ('wire slot_stop=',"""// Predecode geometry into the same pipeline as the data.
 // A rejected frame cannot bind the mode or issue a memory write.
 always @(posedge mem_clk or posedge reset)begin
   if(reset)begin @family@_small<=0;@family@_bound<=0;end
   else begin
     if(captured && pending_command==0 && !@family@_bound)@family@_small<=pending_arg[2];
     if(load_begin)@family@_bound<=1;
   end
 end
 wire slot_stop="""))
    declaration=('module nes_spi_boot(', 'module nes_spi_boot(output wire @family@_small,')
    if memory_only:
        declaration=(' nes_rom_spi_check control(', ' wire @family@_small;\n nes_rom_spi_check control(')
    memory_ports=[
         ('boot(.check_enable','boot(.@family@_small(@family@_small),.check_enable'),
         ('content_lifetime(.mem_clk','content_lifetime(.@family@_small(@family@_small),.mem_clk')]
    assert not (selector_only and memory_only)
    patch(b/'nes_spi_boot.sv',declaration,
         ('control(.check_enable','control(.@family@_small(@family@_small),.check_enable'),
         *([] if selector_only else memory_ports))
    if not memory_only:
        bind_nes_domain(b,family,patch,selector_only=selector_only)
    # After byte 5 the command, argument and inverse are stable for the
    # entire CRC and trailer. Keep error priority and SS edge unchanged.
    patch(b/'nes_rom_spi.sv',
         ("else if(command>8'h6a || (command!=8'h61 && command!=8'h68 && ((command==8'h60)?(@family@_bound || (arg & 8'hfa)!=8'h42):(command==8'h64)?arg>1:arg!=0)))pending_header_error<=3;",
          'else if(invalid_control)pending_header_error<=3;'),
         ('else if(crc!=received_crc || tail!=8\'ha5 || arg_not!=~arg)', "else if(crc!=received_crc || tail!=8'ha5 || invalid_inverse)"),
         ('wire slot_stop=', """reg invalid_control,invalid_inverse;
 always @(posedge mem_clk)begin
   invalid_inverse<=arg_not!=~arg;
   invalid_control<=command>8'h6a || (command!=8'h61 && command!=8'h68 &&
     (cmd60 ? (@family@_bound || (arg & 8'hfa)!=8'h42) : command==8'h64 ? arg>1 : arg!=0));
 end
 wire slot_stop="""))


def bind_nes_domain(b,family,patch,*,selector_only=False):
    # Stable throughout RUN. Reuse the existing mask port through NES.
    patch(b/'nes_live_joint.sv', ('nes_probe dut(.*);',"""wire @family@_mem;
 // The configuration is stable from accepted BEGIN until FPGA reset.
 // The NES domain stays in reset through the complete ROM load.
 (* preserve *) reg @family@_meta,@family@_small;
 always @(posedge clk)begin @family@_meta<=@family@_mem;@family@_small<=@family@_meta;end
 nes_probe dut(.*);"""),
         ('loader_boot(.source_local_reset207','loader_boot(.@family@_small(@family@_mem),.source_local_reset207'),
         *([] if selector_only else [('nes_rom_early rom_service(','nes_rom_early rom_service(.@family@_small(@family@_small),')]))
    # Only the first stage crosses from the unrelated mem_clk to NES. The
    # second stage and all consumers keep their ordinary setup/hold checks.
    crossing = ('-from [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|'
                'nes_rom_spi_check:control|@family@_small}] -to [cdc181_exact {nes_live_joint:core|@family@_meta}]')
    crossing = crossing.replace('@family@_',family+'_')
    with (b/'board.sdc').open('a') as fp:
        fp.write('\nset_max_delay 45.454 '+crossing+'\nset_false_path -hold '+crossing+'\n')


def board(dst):
    s = PROBES / 'nes-cart1144/fit-fcgx/inputs'
    b = dst / 'fcgu'
    shutil.copytree(s, b)
    bind_geometry(b, 'fcg', 'ba', 'ab', 'ac')
    edit(b/'nes_source_epoch207.sv', ('module nes_source_epoch207(', 'module nes_source_epoch207(input wire fcg_small,'),
         ("loaded_bytes!=20'h80000", "loaded_bytes!=(fcg_small ? 20'h40000 : 20'h80000)"))
    edit(b/'nes_rom_boot.sv',('module nes_rom_boot(', 'module nes_rom_boot(input wire fcg_small,'),
         ('loader(.check_loaded','loader(.fcg_small(fcg_small),.check_loaded'),
         ("check_address < 20'h80000","check_address < (fcg_small ? 20'h40000 : 20'h80000)"),
         ('check_address[18] ?', '(fcg_small ? check_address[17] : check_address[18]) ?'),
         ('22\'h200000 | check_address[17:0]',"22'h200000 | {check_address[17] & ~fcg_small,check_address[16:0]}"),
         ("(raw_check_address[21] ? 20'h40000 : 20'd0) | raw_check_address[17:0]",
          "{1'b0,raw_check_address[21] & ~fcg_small,fcg_small ? raw_check_address[21] : raw_check_address[17],raw_check_address[16:0]}"))
    edit(b/'nes_rom_loader.sv',('input wire load_begin,','input wire fcg_small,load_begin,'),
         ("wire [19:0] total=20'h80000;", """wire [19:0] total=fcg_small ? 20'h40000 : 20'h80000;
 wire writing_chr=fcg_small ? loaded_bytes[17] : loaded_bytes[18];"""),
         ('loaded_bytes[18]?', 'writing_chr?',4),
         ("{4'd0,loaded_bytes[17:0]}","{4'd0,loaded_bytes[17] & ~fcg_small,loaded_bytes[16:0]}"))
    edit(b/'nes_probe.sv', ('module nes_probe(', 'module nes_probe(input wire fcg_small,'),
         ("21'h03ffff", "(fcg_small ? 21'h01ffff : 21'h03ffff)"),
         ("20'h3ffff", "(fcg_small ? 20'h1ffff : 20'h3ffff)"))
    edit(b/'cart_nrom.sv',
         ("prg_ain[14] ? 4'hf : bank","(prg_ain[14] ? 4'hf : bank) & prg_mask[17:14]"),
         ("4'h8,hint,","4'h8,hint & chr_mask[17:10],"),
         ("4'h8,chr[8*chr_ain_orig[12:10]+:8],","4'h8,chr[8*chr_ain_orig[12:10]+:8] & chr_mask[17:10],"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire fcg_small,'),
         ("25'h40000", "(fcg_small ? 25'h20000 : 25'h40000)"),
         ("22'h240000", "(fcg_small ? 22'h220000 : 22'h240000)",2))




def policy(s):
    # One table shared by the H1 object and both LTO callers. Bits 0/1 mean
    # no battery unconditionally / only when the cart has no battery flag.
    groups = [
        'm5d vrc7b vrc4b v23s v23l ax256 ser32 cd11 ux512 fcgx fcg unh unv '
        'vrc2a vrc4d m190 m7 vrc6 m4-32 m3 t48 nr0 fm1 fme uorom cn128 ex5s txs',
        'uorb tf su mx195 mx195s ex5w s1rom m4b m4sh m4sc m4lc',
        'chrram sx16 m7 m5 m1 sx 191 192 tb m165 su ex5r uorom uorb mx195 '
        'mx195s unh unv ux512 ax256 m5s m5d m5g m5p',
    ]
    table = [0]*62
    for bit, names in enumerate(groups):
        for name in names.split():
            profile = PLAN['routes'][name]
            assert 'when' not in profile
            table[int(profile['id'],16)-124] |= 1 << bit
    f = s/'nes_mmc479.h'
    text = f.read_text()
    text = text[:text.index('static inline int nes_no_battery')] + """int nes_no_battery(void);
""" + text[text.index('extern uint32_t nes_content_crc;'):]
    f.write_text(text[:text.index('static __attribute__((noinline,unused)) int nes_pattern_ram')] +
                 "int nes_pattern_ram(void);\n#define NES_PATTERN_RAM nes_pattern_ram()\n")
    with (s/'nes_h1_stm32.c').open('a') as fp:
        fp.write("""
static unsigned cart_flags1311(void){
 static const uint8_t flags[]={""" + ','.join(map(str,table)) + """};
 unsigned i=nes_board_id-0x7cu;
 return i<sizeof flags ? flags[i] : 0;
}
int nes_pattern_ram(void){return !!(cart_flags1311() & 4);}
int nes_no_battery(void){return !!(cart_flags1311() & (nes_cart_battery ? 1 : 3));}
""")
    return table


def arm(dst, mode):
    link = dst/mode/'link'
    shutil.copytree(BASE/mode/'link', link)
    s = link/'src'
    for f, sha in PLAN['archives'][mode]['source_sha256'].items():
        assert hashlib.sha256((s/f).read_bytes()).hexdigest() == sha
    if mode == 'debug':
        count = 0
        for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
            orig = data = f.read_bytes()
            for p in (b'debug', b'DEBUG', b'edition=', b'buf[1]='):
                count += data.count(p+b'1310')
                data = data.replace(p+b'1310', p+b'1311')
            if orig != data:
                f.write_bytes(data)
        assert count == 7
    # Leave the table indices reserved even for superseded UxROM routes.
    edit(s/'nes_menu_diagnostic.c', (r'"fcgx\0" "fcg\0"',r'"f16\0" "f16\0"'))
    loader = s/('nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc')
    edit(loader, ('/sd2snes/nes-fcgx.bi3','/sd2snes/nes-f16.bi3'))
    edit(s/'nes_mmc479.h',
         ('#define NES_BEGIN_SIZE (', """#define NES_BEGIN_SIZE (nes_board_id==0xab ? 64u : nes_board_id==0xac ? 68u : """))
    edit(s/'nes_h1_stm32.c',
         ('static bool sd_query(', """// FCG v1 has a distinct initial identity. All later queries require the
// logical ID selected by the CRC-checked BEGIN, before the first data byte.
#define sd_query(io,s) sd_query_id(io,s,NES_MMC479_BOARD_ID)
static bool sd_query_id("""),
         ('static bool sd_query_id(const struct nes_rom_spi_io *io,struct nes_rom_spi_status *s)',
          'static bool sd_query_id(const struct nes_rom_spi_io *io,struct nes_rom_spi_status *s,uint8_t expected)'),
         ('rx[1]!=NES_MMC479_BOARD_ID','rx[1]!=expected'))
    edit(s/'nes_run136.inc',('if(!sd_query(io,&s)||s.flags||s.count)',
        'if(!sd_query_id(io,&s,(nes_board_id==0xab||nes_board_id==0xac)?0xba:nes_board_id)||s.flags||s.count)'))
    policy(s)
    for f in s.glob('nes_*.c'):
        f.touch()


if __name__ == '__main__':
    dest = OUT/sys.argv[1]
    if sys.argv[1] == 'capture':
        import play_cart1144
        play_cart1144.OUT = OUT/'captures'
        for game in ('db','dai'):
            play_cart1144.capture(game)
    elif sys.argv[2] == 'board':
        board(dest)
    else:
        for mode in ('debug','release'):
            arm(dest, mode)
