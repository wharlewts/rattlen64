library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.pRSP.all;
use std.textio.all;
entity bench is generic(op:natural:=28; gap:natural:=0; dest:natural:=3; mul:natural:=6; restart:boolean:=false; paired:boolean:=false; tasks:positive:=1); end;
architecture test of bench is
signal clk,ce,rst,halt:std_logic:='0';
signal second:boolean:=false;
signal a:std_logic_vector(9 downto 0);
signal inst:std_logic_vector(31 downto 0);
signal da,di,dout:tDMEMarray;
signal we:std_logic_vector(15 downto 0);
signal entry:unsigned(11 downto 0):=x"000";
type image_t is array(0 to 351) of std_logic_vector(7 downto 0);
type suite_t is array(0 to tasks-1) of image_t;
signal current_task:natural range 0 to tasks-1:=0;
impure function load_image return suite_t is
 file src:text;
 variable line_in:line;
 variable buf:suite_t:=(others=>(others=>x"00"));
begin
 if paired then
  file_open(src,"task.hex",read_mode);
  for i in buf'range loop
   for j in image_t'range loop
    readline(src,line_in);
    hread(line_in,buf(i)(j));
   end loop;
  end loop;
  assert endfile(src) severity failure;
  file_close(src);
 end if;
 return buf;
end;
constant suite:suite_t:=load_image;
-- 0..4 seed sources and multiply operands. VMUDM issues at 6 or 11.
-- LQV V1 and V2 issue at 12 and 13, then 0..4 scalar NOPs.
-- VSAR reads all three slices. SQV exports those and V1..V3.
function word(i:integer; resumed:boolean; image:image_t) return std_logic_vector is
 variable w:std_logic_vector(31 downto 0):=(others=>'0');
begin
 if paired then
  if i<40 then
   w:=image(4*i)&image(4*i+1)&image(4*i+2)&image(4*i+3);
  end if;
 elsif restart and not resumed then
  -- Seed V0 from a previous low result of 1+8, V1=8.
  case i is
   when 0 => w:=x"C8002000";
   when 1 => w:=x"C8012001";
   when 6 => w:=x"4A01001C";
   when 7 => w:=x"4B40001D";
   when 12 => w:=x"E8002007";
   when 13 => w:=x"E8012008";
   when 17 => w:=x"0000000D";
   when others => null;
  end case;
 elsif restart then
  -- Reload V0 and V1, alias VD=VS=V0, then reuse V0 for VSAR.
  if i=0 then w:=x"C8002002";
  elsif i=1 then w:=x"C8012003";
  elsif i=2+gap then w:=std_logic_vector(to_unsigned(16#4A010000#+op,32));
  elsif i=3+gap then w:=x"E8002003";
  elsif i=4+gap then w:=x"4B00001D";
  elsif i=5+gap then w:=x"E800200A";
  elsif i=6+gap then w:=x"4B20001D";
  elsif i=7+gap then w:=x"E800200B";
  elsif i=8+gap then w:=x"4B40001D";
  elsif i=9+gap then w:=x"E800200C";
  elsif i=10+gap then w:=x"E8012001";
  elsif i=14+gap then w:=x"0000000D"; end if;
 elsif i=0 then w:=x"C8012000";
 elsif i=1 then w:=x"C8022001";
 elsif i=2 then w:=x"C8042004";
 elsif i=3 then w:=x"C8052005";
 elsif i=4 then w:=x"C8032006";
 elsif i=mul then w:=x"4A052185";
 elsif i=12 then w:=x"C8012002";
 elsif i=13 then w:=x"C8022003";
 elsif i=14+gap then w:=std_logic_vector(to_unsigned(16#4A020800#+64*dest+op,32));
 elsif i=15+gap then w:=x"4B00029D";
 elsif i=16+gap then w:=x"4B2002DD";
 elsif i=17+gap then w:=x"4B40031D";
 elsif i=22+gap then w:=x"E80A200A";
 elsif i=23+gap then w:=x"E80B200B";
 elsif i=24+gap then w:=x"E80C200C";
 elsif i=25+gap then w:=x"E8012001";
 elsif i=26+gap then w:=x"E8022002";
 elsif i=27+gap then w:=x"E8032003";
 elsif i=31+gap then w:=x"0000000D"; end if;
 return w(7 downto 0)&w(15 downto 8)&w(23 downto 16)&w(31 downto 24);
end;
begin
dut: entity work.RSP_core port map (
  clk1x=>clk,
   ce_1x=>ce,
   reset_1x=>rst,
   PC_trigger=>'0',
  PC_in=>entry,
  break_out=>halt,
  imem_addr=>a,
  imem_dataRead=>inst,
  dmem_addr=>da,
  dmem_dataRead=>di,
  dmem_dataWrite=>dout,
  dmem_WriteEnable=>we,
  reg_RSP_dataRead=>x"00000000",
  reg_RDP_dataRead=>x"00000000",
  ss_reg_we=>'0',
  ss_vreg_we=>'0',
  ss_regs_addr=>"00000",
  ss_vregs_addr=>"000",
  ss_regs_data=>x"00000000");
process(clk)
 variable data:std_logic_vector(127 downto 0);
 variable first:integer;
begin
 if rising_edge(clk) then
  inst<=word(to_integer(unsigned(a)),second,suite(current_task));
  for i in 0 to 15 loop
   di(i)<=x"00";
   if paired then
    if not is_x(da(i)) then
     if unsigned(da(i))<12 then
      di(i)<=suite(current_task)(160+16*to_integer(unsigned(da(i)))+i);
     end if;
    end if;
   elsif i mod 2=1 then
    case da(i) is
     when x"00"=> di(i)<=x"01";
     when x"01"=> di(i)<=x"08";
     when x"02"=> di(i)<=std_logic_vector(to_unsigned(4+i/2,8));
     when x"03"=> di(i)<=std_logic_vector(to_unsigned(32+i/2,8));
     when x"04"=> di(i)<=x"FD";
     when x"05"=> di(i)<=x"01";
     when x"06"=> di(i)<=x"55";
     when others=>null;
    end case;
   elsif da(i)=x"04" then di(i)<=x"FF";
   elsif da(i)=x"05" then di(i)<=x"70";
   elsif da(i)=x"06" then di(i)<=x"55";
   end if;
  end loop;
  if we/=x"0000" and ce='1' then
   first:=-1;
   data:=(others=>'0');
   for i in 0 to 15 loop
    if we(i)='1' then
     if first=-1 then first:=i; end if;
     assert da(i)=da(first) severity failure;
     data(127-8*i downto 120-8*i):=dout(i);
    end if;
   end loop;
   report "STORE "&to_hstring(da(first))&" "&to_hstring(we)&" "&to_hstring(data);
  end if;
  if halt='1' and ce='1' then report "HALT"; end if;
 end if;
end process;
process
 variable resume_at:integer:=-1;
begin
 rst<='1';
 for i in 0 to 80*tasks-1 loop
 if i=4 then rst<='0'; ce<='1'; end if;
  if i=resume_at then ce<='1'; end if;
  wait for 3 ns; clk<='1'; wait for 3 ns; clk<='0';
  if tasks>1 then
   if halt='1' and ce='1' then
    report "ROW "&integer'image(current_task);
    exit when current_task=tasks-1;
    current_task<=current_task+1;
    ce<='0';
    resume_at:=i+9;
   end if;
   next;
  end if;
  if halt='1' and restart and not second then
   if paired then entry<=x"030"; end if;
   second<=true;
   ce<='0';
   resume_at:=i+9;
   report "PAUSE";
  end if;
  if paired and halt='1' and (second or not restart) then
   wait for 3 ns; clk<='1'; wait for 3 ns; clk<='0';
   exit;
  end if;
  exit when not restart and i=49;
 end loop;
 wait;
end process;
end;
