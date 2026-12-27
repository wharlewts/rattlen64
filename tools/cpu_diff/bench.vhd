library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use work.pFunctions.all;
use work.pexport.all;

entity bench is generic (delay : positive := 8); end;
architecture test of bench is
  signal clk1x, clk93, clk2x, mem_request, mem_rnw, mem_done, rdram_granted2x,
    ddr3_DOUT_READY, cpu_done, SS_wren_CPU : std_logic := '0';
  signal rst, SS_reset : std_logic := '1';
  signal mem_address : unsigned(31 downto 0);
  signal mem_size : unsigned(2 downto 0);
  signal mem_dataRead, ddr3_DOUT : std_logic_vector(63 downto 0) := (others=>'0');
  signal cpu_export : cpu_export_type;
begin
  clk1x <= not clk1x after 12 ns;
  clk93 <= not clk93 after 8 ns;
  clk2x <= not clk2x after 6 ns;
  SS_reset <= '0' after 80 ns;
  SS_wren_CPU <= '1' after 800 ns, '0' after 816 ns;
  rst <= '0' after 960 ns;
  dut: entity work.cpu port map (@PORTS@);
  process
    file f:text open read_mode is "program.hex";
    type words is array(0 to 31) of std_logic_vector(31 downto 0);
    variable code:words;
    variable l:line;
    variable a,n:integer;
  begin
    for i in code'range loop
      readline(f,l);
      hread(l,code(i));
    end loop;
    loop
      wait until rising_edge(clk1x) and mem_request='1';
      report "BUS " & to_hstring(mem_address) & " " & to_hstring(mem_size);
      a := (to_integer(mem_address(28 downto 0))-16#b00#)/4;
      n := to_integer(mem_size);
      assert mem_rnw='1' and (n=4 or n=1) severity failure;
      wait until rising_edge(clk2x);
      rdram_granted2x <= '1';
      wait until rising_edge(clk2x);
      rdram_granted2x <= '0';
      for j in 1 to delay loop wait until rising_edge(clk2x); end loop;
      for j in 1 to n loop
        ddr3_DOUT <= byteswap32(code(a+1)) & byteswap32(code(a));
        mem_dataRead <= x"00000000" & byteswap32(code(a));
        ddr3_DOUT_READY <= '1';
        wait until rising_edge(clk2x);
        a := a+2;
      end loop;
      ddr3_DOUT_READY <= '0';
      wait until rising_edge(clk1x);
      mem_done <= '1';
      wait until rising_edge(clk1x);
      mem_done <= '0';
    end loop;
  end process;
  process
  begin
    wait until rst='0';
    for i in 1 to 2000 loop
      wait until rising_edge(clk93);
      if cpu_done='1' then
        report "RET " & integer'image(i) & " " & to_hstring(cpu_export.pc) &
          " " & to_hstring(cpu_export.opcode) & " " & to_hstring(cpu_export.cop0regs(9)) &
          " " & to_hstring(cpu_export.regs(9)) & " " & to_hstring(cpu_export.regs(10));
        if cpu_export.regs(15)=16#2718# then std.env.finish; end if;
      end if;
    end loop;
    assert false report "missing marker" severity failure;
  end process;
end;
