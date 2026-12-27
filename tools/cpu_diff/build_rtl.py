"""Build the pinned MiSTer CPU with portable RAM models, GHDL and local sources."""
from pathlib import Path
import argparse
import re
import subprocess

HERE = Path(__file__).resolve().parent
HEADER = """library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
"""

def interface(data, name):
    match = re.search(rf'entity {name} is\b.*?\bend (?:entity|{name})\s*;', data, re.I|re.S)
    if not match:
        raise ValueError(name)
    return HEADER + match[0]

def models(rtl):
    mlab = (rtl/'RamMLAB.vhd').read_text()
    ram = (rtl/'dpram.vhd').read_text()
    multiply = (rtl/'cpu_mul.vhd').read_text()
    small = HEADER + mlab[mlab.index('entity RamMLAB'):mlab.index('architecture rtl')]
    return small + """
architecture sim of RamMLAB is
 type bank is array(0 to 2**widthad-1) of std_logic_vector(width-1 downto 0);
 signal store : bank := (others => (others => '0'));
begin
 process(inclock) begin
  if rising_edge(inclock) and wren='1' then store(to_integer(unsigned(wraddress))) <= data; end if;
 end process;
 q <= store(to_integer(unsigned(rdaddress)));
end;
""" + interface(ram,'dpram') + """
architecture sim of dpram is
 type bank is array(0 to 2**addr_width-1) of std_logic_vector(data_width-1 downto 0);
 signal store : bank := (others => (others => '0'));
 signal a,b : natural := 0;
begin
 process(clock_a,clock_b) begin
  if rising_edge(clock_a) and clken_a='1' then
   a <= to_integer(unsigned(address_a));
   if wren_a='1' then store(to_integer(unsigned(address_a))) <= data_a; end if;
  end if;
  if rising_edge(clock_b) and clken_b='1' then
   b <= to_integer(unsigned(address_b));
   if wren_b='1' then store(to_integer(unsigned(address_b))) <= data_b; end if;
  end if;
 end process;
 q_a <= store(a); q_b <= store(b);
end;
""" + interface(ram,'dpram_dif') + """
architecture sim of dpram_dif is
 type bank is array(0 to 4095) of std_logic_vector(31 downto 0);
 signal store : bank := (others => (others => '0'));
 signal b : natural := 0;
begin
 assert data_width_a=64 and data_width_b=32 severity failure;
 process(clock_a) variable a : natural; begin
  if rising_edge(clock_a) and clken_a='1' and wren_a='1' then
   a := 2*to_integer(unsigned(address_a));
   store(a) <= data_a(31 downto 0); store(a+1) <= data_a(63 downto 32);
  end if;
 end process;
 process(clock_b) begin
  if rising_edge(clock_b) and clken_b='1' then
   assert wren_b='0' severity failure;
   b <= to_integer(unsigned(address_b));
  end if;
 end process;
 q_b <= store(b); q_a <= (others => '0');
end;
""" + interface(multiply,'cpu_mul') + """
architecture unused of cpu_mul is begin result <= (others => '0'); end;
"""

def build(root, work, ghdl):
    rtl = root.resolve()/'rtl'
    work.mkdir(exist_ok=True)
    (work/'sim.vhd').write_text(models(rtl))
    def run(*args):
        subprocess.run([ghdl,'-a','--std=08','-frelaxed',*args],cwd=work,check=True)
    run('--work=mem','sim.vhd',rtl/'SyncFifoFallThroughMLAB.vhd')
    names = 'functions export cpu_TLB_data cpu_TLB_instr cpu_cop0 cpu_instrcache cpu_datacache divider cpu_FPU_sqrt cpu_FPU cpu'.split()
    run('sim.vhd',*[rtl/(x+'.vhd') for x in names])
    if (HERE/'bench.vhd').exists():
        ports = (rtl/'cpu.vhd').read_text().split('end entity')[0]
        entries = []
        connected = """clk1x clk93 clk2x mem_request mem_address mem_rnw mem_size
            mem_dataRead mem_done rdram_granted2x ddr3_DOUT ddr3_DOUT_READY
            cpu_done cpu_export SS_reset SS_wren_CPU""".split()
        for key, direction, kind in re.findall(r'^\s*(\w+)\s*:\s+(in|out|buffer)\s+(\w+)', ports, re.M):
            value = "'0'" if kind == 'std_logic' else "(others => '0')"
            if direction != 'in':
                value = 'open'
            if key in connected:
                value = key
            if key in ('reset_1x','reset_93'):
                value = 'rst'
            if key in ('ce_1x','ce_93','INSTRCACHEON','DATACACHEON','DISABLE_BOOTCOUNT'):
                value = "'1'"
            if key == 'SS_DataWrite':
                value = 'x"FFFFFFFF80000B00"'
            entries.append(f"{key} => {value}")
        bench = (HERE/'bench.vhd').read_text().replace('@PORTS@',',\n'.join(entries))
        (work/'test.vhd').write_text(bench)
        run('test.vhd')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('work',type=Path)
    p.add_argument('--ghdl',default='ghdl')
    args=p.parse_args()
    build(args.root,args.work,args.ghdl)
