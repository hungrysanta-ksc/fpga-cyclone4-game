# SPDX-License-Identifier: MIT
"""Complete Sunsoft 5B voice controls. See https://www.nesdev.org/wiki/Sunsoft_5B_audio"""
from prepare_gim1445 import OUT,edit,shutil
from palette_gim1445 import compact

def build():
    b=OUT/'extended'/'gim'
    shutil.copytree(OUT/'gim',b,dirs_exist_ok=True)
    compact(b)
    f=b/'cart_nrom.sv'
    edit(f, ('SaveStateBus_Adr[9:2]==9 && SaveStateBus_Adr[1:0]!=3 ? psg_out : ',''),
         ('SaveStateBus_Adr==33 ? state1 : 64\'d0;', 'SaveStateBus_Adr==33 ? state1 : psg_out;'),
         ('// Three fixed-level Sunsoft 5B square channels.','// Three Sunsoft 5B square channels.'),
         ('No noise or envelope in this variant.','Noise and envelope in words 34..35.'),
         ('reg [2:0] disable_tone;','''reg [2:0] disable_tone,disable_noise;
 reg [4:0] noise_period,noise_timer;
 reg [16:0] lfsr;
 reg half;
 reg [15:0] env_period,env_timer;
 reg [3:0] shape;
 reg [4:0] level;
 reg up,halt;'''),
         ('reg [3:0] hi[0:3],vol[0:3];','reg [3:0] hi[0:3];\n (* ramstyle="M9K" *) reg [4:0] vol[0:3];'),
         ('reg [3:0] h,v;', 'reg [3:0] h;reg [4:0] v;'),
         ("if(wr && addr[15:13]==6)sel<=value[3:0];","if(wr && addr[15:13]==6)sel<=(|value[7:4]) ? 4'hf : value[3:0];"),
         ("wire [3:0] index=(polarity || disable_tone[voice]) ? v : 0;",'''wire gate=(polarity || disable_tone[voice]) && (lfsr[0] || disable_noise[voice]);
 wire [4:0] index=gate ? (v[4] ? level : {v[3:0],1'b1}) : 0;'''),
         ('reg [6:0] lut[0:15];','reg [6:0] lut[0:31];'),
         ('vol[wvol]<=init ? 0 : restoring ? ss_data[15:12] : value[3:0];',
          'vol[wvol]<=init ? 0 : restoring ? {ss_data[58],ss_data[15:12]} : value[4:0];'))
    s=f.read_text()
    a=s.index('  lut[0]=0;')
    z=s.index(' wire init=clear!=3;',a)
    amps=[0,0,1,1,1,1,2,2,2,3,3,4,5,6,7,8,10,11,14,16,19,23,27,32,38,45,54,64,76,90,108,127]
    s=s[:a]+''.join(f'  lut[{n}]={v};\n' for n,v in enumerate(amps))+""" end
 wire noise_word=ss_addr==34;
 wire env_word=ss_addr==35;
 assign ss_q=noise_word ? {33'b0,disable_noise,half,noise_timer,noise_period,lfsr} :
             env_word ? {21'b0,halt,up,level,shape,env_timer,env_period} :
             saving && ss_addr[1:0]!=3 ? {5'd0,v[4],disable_tone,sel,tick,output_level,total,counter,v[3:0],h,l} : 64'd0;
 always @(posedge clk)begin
   if(reset)begin
     disable_noise<=7;half<=0;noise_timer<=0;noise_period<=0;lfsr<=1;
     env_period<=0;env_timer<=0;shape<=0;level<=0;up<=0;halt<=1;
   end else if(ss_we)begin
     if(noise_word){disable_noise,half,noise_timer,noise_period,lfsr}<=ss_data[30:0];
     if(env_word){halt,up,level,shape,env_timer,env_period}<=ss_data[42:0];
   end else if(ce)begin
     if(&tick)begin
       half<=!half;
       if(half)begin
         if(noise_timer+6'd1>=noise_period)begin
           noise_timer<=0;lfsr<={lfsr[0]^lfsr[3],lfsr[16:1]};
         end else noise_timer<=noise_timer+1'b1;
       end
       if(!halt)begin
         if(env_timer+17'd1>=env_period)begin
           env_timer<=0;
           if((up && &level)||(!up && !level))begin
             if(!shape[3])begin halt<=1;level<=0;end
             else if(shape[0])begin halt<=1;if(shape[1])level<=~level;end
             else if(shape[1])up<=!up;
             else level<=~level;
           end else level<=up ? level+1'b1 : level-1'b1;
         end else env_timer<=env_timer+1'b1;
       end
     end
     if(strobe)case(sel)
       6:noise_period<=value[4:0];
       7:disable_noise<=value[5:3];
       11:env_period[7:0]<=value;
       12:env_period[15:8]<=value;
       13:begin shape<=value[3:0];up<=value[2];halt<=0;level<=value[2]?0:31;env_timer<=0;end
       default:;
     endcase
   end
 end
"""+s[z:]
    f.write_text(s)
if __name__=='__main__':build()
