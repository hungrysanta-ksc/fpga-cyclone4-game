   for(int bits=0;bits<16;bits++)begin
    write_reg('h8000,0);
    write_reg('ha001,'hf0);
    write_reg('h8000,'h20);
    check_window(0);
    write_reg('ha001,bits<<4);
    check_window(bits);
    for(int i=0;i<8;i++)begin
     lane=i;#1;saved[i*8+:8]=dout[7:0];
    end
    write_reg('h8000,0);
    check_window(0);
    load=1;tick();load=0;
    check_window(bits);
   end
   $display("PASS MMC6 PRG, CHR, mirror, 16 permissions, 8192 addresses, driven zero/open bus, disable and state");
   $finish;
 end
 task check_window(input int bits);
  for(int a='h6000;a<'h8000;a++)begin
   bit rd,wen,zero;
   rd=a>='h7000 && bits[a[9]?3:1];
   wen=rd && bits[a[9]?2:0];
   zero=a>='h7000 && !rd && (bits[3] || bits[1]);
   addr=a;wr=0;#1;
   if(ok!==rd || drive!==zero || (zero && pd!==0) || (rd && prg!==('h3c0000+(a&1023))))
    $fatal(1,"read %h mask %h ok %b drive %b address %h",addr,bits,ok,drive,prg);
   wr=1;#1;
   if(ok!==wen || drive!==0 || (wen && prg!==('h3c0000+(a&1023))))
    $fatal(1,"write %h mask %h ok %b address %h",addr,bits,ok,prg);
   wr=0;
  end
 endtask
endmodule
