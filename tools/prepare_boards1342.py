# SPDX-License-Identifier: MIT
"""Share CNROM and Color Dreams with their original checkpoint encodings."""
import shutil
import sys
from prepare_boards1311 import PROBES,REPO,edit,bind_geometry

OUT=PROBES/'nes-window1342'
PRIOR=PROBES/'nes-window1340'
BASE=PRIOR/'arm01'
CN=PROBES/'nes-cart1127/fit-m3/inputs'
CD=PROBES/'nes-cart1146/fit-cd11/inputs'
TREE='cdu'
NAME='nes-cdu.bi3'


def board(dst,predecode=True,stage=True):
    b=dst/TREE
    shutil.copytree(CN,b)
    spi=b/'nes_rom_spi.sv'
    boot=b/'nes_spi_boot.sv'
    live=b/'nes_live_joint.sv'
    edit(spi,("((arg&8'h82)!=8'h02 || arg[6:5]==2'b10)", "(arg!=2 && arg!=3)"))
    edit(boot,('control(.nr_config(nr_config),.check_enable','control(.check_enable'))
    edit(live,('loader_boot(.nr_config(nr_config_raw),.source_local_reset207','loader_boot(.source_local_reset207'))
    # CN keeps bits 2..6. Only 82/83 bind Color Dreams. The shared selector
    # synchronizes into the NES domain before reset release.
    bind_geometry(b,'cd','d0','81','af',selector_only=True)
    edit(spi,('cd_small<=pending_arg[2];','cd_small<=pending_arg[7];'),
         ("(arg & 8'hfa)!=8'h42","((arg&8'h82)!=8'h02 || arg[6:5]==2'b10) && arg[7:1]!=7'h41"),
         ('nr_config<={pending_arg','if(!cd_bound)nr_config<={pending_arg'))
    edit(boot,('control(.cd_small','control(.nr_config(nr_config),.cd_small'),
         ('boot(.short_prg','boot(.cd(cd_small),.short_prg'),
         ('content_lifetime(.mem_clk','content_lifetime(.cd(cd_small),.mem_clk'))
    edit(live,('loader_boot(.cd_small','loader_boot(.nr_config(nr_config_raw),.cd_small'),
         ('nes_rom_early rom_service(', 'nes_rom_early rom_service(.cd(cd_small),'))
    edit(b/'nes_source_epoch207.sv',('module nes_source_epoch207(', 'module nes_source_epoch207(input wire cd,'),
         ("!(loaded_bytes==20'h06000","(cd ? loaded_bytes!=20'h40000 : !(loaded_bytes==20'h06000"),
         ("20'h10000)||load_begin","20'h10000))||load_begin"))
    edit(b/'nes_rom_service.sv',('module nes_rom_early(', 'module nes_rom_early(input wire cd,'),
         ("cpumem_addr<25'h08000","cpumem_addr<25'h20000 && (cd || ~|cpumem_addr[16:15])"),
         ("ppumem_addr<22'h208000","ppumem_addr<22'h220000 && (cd || ~|ppumem_addr[16:15])"),
         ("ppu_prefetch_address<22'h208000","ppu_prefetch_address<22'h220000 && (cd || ~|ppu_prefetch_address[16:15])"))
    edit(b/'nes_probe.sv',('input wire [4:0] nr_config,','input wire cd_small,input wire [4:0] nr_config,'),
         ("{45'd0,nr_config,14'd0}","{44'd0,cd_small,nr_config,14'd0}"))
    edit(b/'cart_nrom.sv',
         ('// Stable until STOP. Preserve the original M3 checkpoint word and lane.',"""// Same checkpoint lane, low two bits for CNROM, six bits for Color Dreams.
wire cd=flags[19];"""),
         ('reg [1:0] bank;',"""reg [5:0] page;
wire [5:0] written=cd ? {prg_din[7:4],prg_din[1:0]} : {4'd0,prg_din[1:0]&mask};
wire [3:0] bank=cd ? page[5:2] : {2'b00,page[1:0]};"""),
         ('wire [1:0] next_bank','wire [3:0] next_bank'),
         ('? prg_din[1:0]&mask : bank;', '? (cd ? prg_din[7:4] : written[3:0]) : bank;'),
         ('bank<=0;', 'page<=0;'),
         ('bank<=SaveStateBus_Din[1:0]&mask;', "page<=SaveStateBus_Din[5:0] & (cd ? 6'h3f : {4'd0,mask});"),
         ('bank<=prg_din[1:0]&mask;', 'page<=written;'),
         ("{62'd0,bank}","{58'd0,page}"),
         ("{10'd0,prg_ain[14]","cd ? (prg_ain[15] ? {8'd0,page[1:0],prg_ain[14:0]} : 25'h3fffff) : {10'd0,prg_ain[14]"),
         ("{7'h40,", "{5'h10,",2),
         ('vram_a10=flags[14]', 'vram_a10=cd || flags[14]'))
    edit(b/'nes_rom_loader.sv',
         ('input wire [1:0] bank_mask','input wire cd,input wire [1:0] bank_mask'),
         ("total={","total=cd ? 20'h40000 : {"),
         ("wire pattern=(","wire pattern=cd ? loaded_bytes[17] : ("),
         ("byte_address=pattern ?", "byte_address=cd ? {pattern,4'd0,loaded_bytes[16:0]} : pattern ?"))
    edit(b/'nes_rom_boot.sv',
         ('input wire [1:0] bank_mask','input wire cd,input wire [1:0] bank_mask'),
         ('loader(.bank_mask', 'loader(.cd(cd),.bank_mask'),
         ('address_valid=check_address <', "address_valid=cd ? check_address<20'h40000 : check_address <"),
         ('physical_check_address=(', "physical_check_address=cd ? {check_address[17],4'd0,check_address[16:0]} : ("),
         ('assign check_response_address=raw_check_address', "assign check_response_address=cd ? {2'd0,raw_check_address[21],raw_check_address[16:0]} : raw_check_address"))


    if predecode:
        # Only complete, loaded cartridges can be checked. Geometry is
        # stable long before the first read. Every size is 8 KiB aligned.
        edit(b/'nes_rom_boot.sv',
             ("wire address_valid=cd ? check_address<20'h40000 : check_address < ({(short_prg ? 7'd3 : 7'd5)+{5'd0,bank_mask},13'd0});",
              """reg [6:0] check_pages;
 always @(posedge mem_clk) check_pages<=cd ? 7'd32 : (short_prg ? 7'd3 : 7'd5)+{5'd0,bank_mask};
 wire address_valid=check_address[19:13]<check_pages;"""))
    if stage:
        # Decouple the readback limit comparison from the PSRAM address
        # enable. The ordinary ROM port and the response tag stay unchanged.
        edit(b/'nes_rom_boot.sv',
             ('assign check_ready=check_active && raw_check_ready;',"""reg queued;
 reg [21:0] queued_address;
 always @(posedge mem_clk or posedge reset)
  if(reset)queued<=0;
  else queued<=check_active && check_request && raw_check_ready && !queued && address_valid;
 always @(posedge mem_clk) queued_address<=layout(physical_check_address);
 assign check_ready=check_active && raw_check_ready && !queued;"""),
             ('!raw_check_ready || !address_valid','!raw_check_ready || queued || !address_valid'),
             ('.check_request(check_request && address_valid && !check_failed)', '.check_request(queued && check_active)'),
             ('.check_address(layout(physical_check_address))','.check_address(queued_address)'))


def arm(dst):
    for mode in ('debug','release'):
        link=dst/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        edit(s/'nes_menu_diagnostic.c',(r'"m3\0"',r'"cdu\0"'),(r'"cd11\0"',r'"cdu\0"'))
        edit(s/'nes_run136.inc',('unsigned initial=', 'unsigned initial=(nes_board_id==0x81 || nes_board_id==0xaf) ? 0xd0 : '))
        edit(s/'nes_mmc479.h',('NES_BEGIN_SIZE (nes_board_id==0x82', 'NES_BEGIN_SIZE (nes_board_id==0xaf || nes_board_id==0x82'))
        if mode=='debug':
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1340')
                    data=data.replace(prefix+b'1340',prefix+b'1342')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if sys.argv[2]=='arm':arm(trial)
    elif sys.argv[2]=='board':board(trial,predecode=trial.name!='trial01',stage=trial.name not in ('trial01','trial02'))
    else:raise ValueError(sys.argv[2])
