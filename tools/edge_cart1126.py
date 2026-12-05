"""NROM late second-plane read with the real paired PSRAM bus."""
from prepare_cart1126 import OUT, PRIOR, rom
from edge_cart1120 import fixture as background
from test_cart1091 import simulate

def fixture(s):
    s=background(s)
    for old,new in [
        ("e201481520240a90","e201402fe42017fa"),
        ("TARGET=CPU?22'h03ff10:22'h240a90","TARGET=CPU?22'h03ff10:22'h2017f2"),
        ("22'h240a90","22'h2017fa"),("14'h1a90","14'h17fa"),
        ("265:102","265:208"),("90:152","90:94"),
        ("pattern['h40a90]","pattern['h17fa]"),
        ("pattern[0:524287]","pattern[0:8191]"),("p[18:4]","p[12:4]"),
        ("22'h200a90","22'h2017f3"),
        ("nes_probe core(","nes_probe core(.nr_config(2'b01),"),
        # The logged row is all zero. Also exercise distinct planes so a
        # swapped or stale byte cannot masquerade as a correct reply.
        ("   scenario=1;start();","""   pattern['h17f2]=8'h96;pattern['h17fa]=8'h69;
   start();repeat(24)@(negedge clk);
   if(failed || bad || grant<0 || arrival<0 || used<arrival)$fatal(1,"paired byte");
   $display("PASS distinct low=96 high=69");
   // A late sample outside background rendering must still fault normally.
   for(int mode=0;mode<3;mode++) begin
     scenario=4;start();
     case(mode)
       0:force core.core.ppu.is_rendering_d=0;
       1:force core.core.ppu.read_2007_delayed=1;
       2:force core.core.ppu.write_2007_delayed=1;
     endcase
     repeat(24)@(negedge clk);
     if(stalls || !failed || code!=2)$fatal(1,"unrelated read changed %d",mode);
   end
   $display("PASS no hold on blank or PPUDATA pipelines");
   scenario=1;start();""")
    ]:
        assert old in s,old
        s=s.replace(old,new)
    return s

def edge():
    for fix,src in enumerate((PRIOR,OUT)):
        simulate('boko',fix,board_path=src/'nr0',output=OUT,fixture=fixture,
                 log_name='edge',cartridge=rom('boko').read_bytes())
