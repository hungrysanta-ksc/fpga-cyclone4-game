# SPDX-License-Identifier: MIT
"""JBR. 512K PRG + 256K CHR, ExRAM attributes, 8K battery, two MMC5 pulses."""
from prepare_boards1311 import PROBES,edit
from pathlib import Path
import shutil
BASE=PROBES/'nes-window1345/trial01/fit/inputs'
OUT=PROBES/'nes-window1445/jbr'
def build():
    b=OUT/'jbr'
    shutil.copytree(BASE,b,dirs_exist_ok=True)
    edit(b/'nes_probe.sv',(".ext_audio('0)",".ext_audio(1'b1)"),("{2'b00,!mz_small,18'h3ffff}","21'h07ffff"),("{1'b0,{2{!mz_small}},17'h1ffff}","20'h3ffff"))
    edit(b/'nes_rom_spi.sv',("mz_bound ? (mz_small ? 8'h9c : 8'hb7) : 8'hd3","8'hc6"),
        ("(arg & 8'hfa)!=8'h42","arg[7:1]!=7'd1"),('mz_small<=pending_arg[2]',"mz_small<=0"))
    for n in ('nes_source_epoch207','nes_rom_loader','nes_rom_boot'):
        p=b/(n+'.sv')
        if n=='nes_rom_boot':
            edit(p,("short_prg ? check_address<22'h060000 : check_address<22'h100000","check_address<22'h0c0000"))
        else:
            edit(p,("short_prg ? 22'h060000 : 22'h100000","22'h0c0000"))
    edit(b/'nes_rom_loader.sv',("(short_prg ? 13'h05ff : 13'h0fff)","13'h0bff"))
    sdc=b/'board.sdc'
    sdc.write_bytes(b''.join(l for l in sdc.read_bytes().splitlines(True) if b'|mz_meta}' not in l))
    p=b/'cart_nrom.sv'
    edit(p,("assign audio=audio_in;",''),("assign prg_dout=cpu_override ? cpu_byte : base_byte;", """
// The board only uses the direct-volume, length-hold subset of MMC5.
reg half;
reg [1:0] enables;
wire [1:0] playing;
wire [3:0] p0,p1;
wire [63:0] pulses;
wire step=ce && !paused;
wire restore_pulses=SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr==36;
wire sound_enable=prg_ain==16'h5015;
wire sound_write=prg_write && prg_ain[15:3]==13'h0a00;
always @(posedge clk)begin
 if(reset){half,enables}<=0;
 else if(restore_bank && paused && SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==7)
   {half,enables}<=Savestate_MAPRAMWriteData[2:0];
 else if(step)begin
   half<=!half;
   if(prg_write && sound_enable) enables<=prg_din[1:0];
 end
end
pulse_jbr1445 a(.clk(clk),.reset(reset),.step(step),.half(half),.wr(prg_write),
 .hi(sound_write && prg_ain[2:0]==3),.lo(sound_write && prg_ain[2:0]==2),
 .ctl(sound_write && prg_ain[2:0]==0),.ena(sound_enable),.bit_en(sound_enable ? prg_din[0] : enables[0]),
 .data(prg_din),.load(restore_pulses),.state_in(SaveStateBus_Din[31:0]),.state_out(pulses[31:0]),.level(p0),.playing(playing[0]));
pulse_jbr1445 b(.clk(clk),.reset(reset),.step(step),.half(half),.wr(prg_write),
 .hi(sound_write && prg_ain[2:0]==7),.lo(sound_write && prg_ain[2:0]==6),
 .ctl(sound_write && prg_ain[2:0]==4),.ena(sound_enable),.bit_en(sound_enable ? prg_din[1] : enables[1]),
 .data(prg_din),.load(restore_pulses),.state_in(SaveStateBus_Din[63:32]),.state_out(pulses[63:32]),.level(p1),.playing(playing[1]));
wire [4:0] sum={1'b0,p0}+{1'b0,p1};
assign audio={1'b0,audio_in[15:1]}+{2'b0,sum,9'd0};
assign prg_dout=sound_enable ? {6'd0,playing} : cpu_override ? cpu_byte : base_byte;"""),
      ('assign prg_bus_write=prg_ain','assign prg_bus_write=sound_enable || prg_ain'),
      ("assign SaveStateBus_Dout = SaveStateBus_Adr==32 ? {56'd0,mapper_byte} :", """assign SaveStateBus_Dout = SaveStateBus_Adr==36 ? pulses :
   SaveStateBus_Adr==32 ? {56'd0,(Savestate_MAPRAMAddr[2:0]==7 ? {5'd0,half,enables} : mapper_byte)} :"""),
      ('assign source=nt_map[{ppu[11:10],1\'b0}+:2];',"assign source={1'b0,ppu[10]};"),
      ('always @* case(bank_number)','always @* case(cpu[14:13])'),
      ('assign prg={selected[6:0],cpu[12:0]};','assign prg={chosen[6:0],cpu[12:0]};'),
      ('!forced_rom && !selected[7]',"cpu[14:13]!=3 && !chosen[7]"),
      ('wire [63:0] regs={6\'d0,fill_color,fill_tile,bank7,bank6,bank5,bank4,nt_map,ex_mode,protect2,protect1,mode};',
       "wire [63:0] regs={16'd0,bank7,bank6,bank5,bank4,8'h44,2'd0,protect2,protect1,2'd3};"),
      ('LARGE_CHR(1)','LARGE_CHR(0)'),('wire [19:0] chr, prediction;', 'wire [17:0] chr, prediction;'),
      ('chr[18:0]&chr_mask[18:0]','chr'),('prediction[18:0]&chr_mask[18:0]','prediction'))
    with p.open('ab') as f:f.write(Path(__file__).with_name('pulse_jbr1445.sv').read_bytes().rstrip(b'\r\n')+b'\r\n')
    p=b/'nes_exrom_voyage1073.sv'
    edit(p,('wire set_b = tall_sprites && (in_frame ? !sprite_window : last_set_b);',"wire set_b = 1'b0;"),
         ('wire [2:0] page=lookup[12:10] | bank_mask;', 'wire [2:0] page=lookup[12:10];'),
         ('case(chr_mode)',"case(2'd3)"),
         ('write_cpu_reg && cpu>=16\'h5120 && cpu<=16\'h512b)) chr_bank[wr_index]<=wr_byte;', "write_cpu_reg && cpu[15:3]==13'h0a24)) chr_bank[wr_index[2:0]]<=wr_byte;"),
         ('chr_bank[bank_index]',"chr_bank[bank_index[2:0]]"), ('read_bank_state ? bank[7:0]',"read_bank_state ? (bank_index[3] ? 8'd0 : bank[7:0])"),
         ('if((state_bank_write && bank_byte)', 'if((state_bank_write && state_reg==1)'))
    simulation()
    town()

def town():
    # PPUMASK $F8 is used continuously in town. The receiver's six-bit
    # palette cannot express global attenuation. Preserve all palette
    # indices at normal brightness, without relaxing partial RGB guards.
    edit(OUT/'jbr/nes_native_frame201.sv',
         ('.emphasis(emphasis),',".emphasis((&emphasis) ? 3'd0 : emphasis),"),
         ('.display_mask(display_mask),.palette(palette),',
          ".display_mask({(&display_mask[7:5]) ? 3'd0 : display_mask[7:5],display_mask[4:0]}),.palette(palette),"))

def simulation():
    """Questa requires declarations preceding first use. Move only bare nets."""
    dst=OUT/'jbr'
    # Only the old Quartus input snapshot used the original declaration order.
    f=dst/'cart_nrom.sv'
    nets=b'reg half;\nreg [1:0] enables;\nwire [63:0] pulses;\n'
    data=f.read_bytes()
    for n in nets.splitlines(True):
        assert data.count(n)==1,n
        data=data.replace(n,b'')
    f.write_bytes(data.replace(b'assign SaveStateBus_Dout =',nets+b'assign SaveStateBus_Dout ='))
if __name__=='__main__':build()
