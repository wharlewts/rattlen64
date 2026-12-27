-- Tag-only experiment. Memory data, execution and bus timing are out of scope.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity bench is end;
architecture test of bench is
    signal clk, enable, hit : std_logic := '0';
    signal command : unsigned(4 downto 0) := (others => '0');
    constant line : unsigned(31 downto 0) := x"80000B40";
    signal address : unsigned(31 downto 0) := line;
begin
    dut: entity work.cpu_instrcache port map (
        clk1x => '0', clk2x => '0', clk93 => clk, reset_93 => '0',
        ce_93 => '1', SS_reset => '0', ram_request => open,
        ddr3_DOUT => (others => '0'), ddr3_DOUT_READY => '0',
        read_select => '0', read_addr1 => line, read_addr2 => line,
        read_addrCompare1 => x"00000B40", read_addrCompare2 => x"00000B40",
        read_hit => hit, read_data => open, fill_request => '0',
        fill_addrData => (others => '0'), fill_addrTag => line, fill_done => open,
        CacheCommandEna => enable, CacheCommand => command,
        CacheCommandAddr => address, TagLo_Valid => '1', TagLo_Addr => (others => '0'));
    process
        procedure tick is
        begin
            wait for 2 ns; clk <= '1'; wait for 2 ns; clk <= '0'; wait for 2 ns;
        end procedure;
        procedure issue(op : natural; addr : unsigned(31 downto 0)) is
        begin
            command <= to_unsigned(op, 5); address <= addr;
            enable <= '1'; tick;
            enable <= '0'; tick;
        end procedure;
        procedure trial(op : natural; addr : unsigned(31 downto 0)) is
        begin
            issue(8, line);  -- Index Store Tag I, valid physical tag zero
            assert hit = '1' report "failed to seed tag" severity failure;
            issue(op, addr);
            report "TAG " & integer'image(op) & " " & to_hstring(addr) & " " & std_logic'image(hit);
        end procedure;
    begin
        trial(16, line + 32);      -- different index
        trial(16, line);           -- matching index and tag
        trial(16, line + 16384);   -- same index, conflicting physical page
        trial(0, line + 16384);    -- unconditional invalidation
        wait;
    end process;
end;
