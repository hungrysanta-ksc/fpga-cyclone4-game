"""Exercise both pattern halves, the real snapshot bus and resumed FF2 CPU."""
from prepare_cart1090 import ROOT


def widen(tb,board):
    source=(board/"nes_live_joint.sv").read_text()
    mux=source[source.index(" wire slot=shadow_slot"):source.index(" wire fine_receipt;")]
    fixture=(ROOT/"tests/nes-functional/sx16_memory1090.svh").read_text().replace("@MUX@",mux)
    tb=tb[:tb.index("wire [18:0] sx_addr;")]+fixture+tb[tb.index(" nes_checkpoint_memory #"):]
    return (tb.replace("reg [12:0] scan_address=0;","wire [13:0] scan_address;")
            .replace(".sx_addr(sx_addr),.sx_oe(sx_oe),.sx_we(sx_we),.sx_data(sx_data),",
                     ".sx_addr(battery_addr),.sx_oe(battery_oe),.sx_we(battery_we),.sx_data(RAM_DATA),.sx_out(battery_out),.sx_drive(battery_drive),.chr_changed(changed),.changed_group(group_id),")
            .replace(".state_address(battery?",".state_address(inject ? {11'h80,pattern_addr} : battery?")
            .replace(".state_write(battery?",".state_write(inject || (battery?").replace("bw:sw),","bw:sw)),")
            .replace(".state_wdata(battery?",".state_wdata(inject ? sx_pattern(pattern_addr) : battery?")
            .replace("checkpoint[1634+i/8]","checkpoint[2658+i/8]")
            .replace("for(int i=0;i<32768;i++)sx_memory[i]=sx_pattern(i);",
                     """for(int i=0;i<32768;i++)sx_memory[i]=sx_pattern(i);
  inject=1;
  for(int i=0;i<16384;i++)begin pattern_addr=i;@(negedge clk);if(!accepted)$fatal(1,"pattern write");end
  inject=0;""")
            .replace("if(loads!=WORDS)", """for(int i=0;i<16384;i++)if(checkpoint[98+i/8][8*(i%8)+:8]!==sx_pattern(i))$fatal(1,"CHR save %d",i);
  if(loads!=WORDS)""")
            .replace('  $display("PASS cartridge CPU resume',"""  check_mirror();
  $display("PASS cartridge CPU resume"""))


if __name__=="__main__":
    from test_cart_resume1059 import run
    run(1,sxrom="wide")
