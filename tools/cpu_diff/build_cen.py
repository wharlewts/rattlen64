"""Link a CPU-only entry point to an existing native CMake build."""
from pathlib import Path
import shlex
import subprocess
import sys

def build(build_dir):
    target = build_dir / 'CMakeFiles/cen64.dir'
    flags = (target / 'flags.make').read_text().splitlines()
    cmd = shlex.split((target / 'link.txt').read_text())
    if cmd.count('CMakeFiles/cen64.dir/cen64.c.o') != 1:
        raise ValueError("unexpected build layout")
    obj = 'diff_cpu.o'
    opts = [word for line in flags if line.startswith(('C_DEFINES =','C_INCLUDES =','C_FLAGS ='))
            for word in shlex.split(line.split('=',1)[1])]
    src = Path(__file__).resolve().with_name('cen_trace.c')
    subprocess.run([cmd[0], *opts, '-c', src, '-o', obj], cwd=build_dir, check=True)
    cmd[cmd.index('CMakeFiles/cen64.dir/cen64.c.o')] = obj
    cmd.remove('CMakeFiles/cen64.dir/os/posix/main.c.o')
    cmd[cmd.index('-o')+1] = 'diff_cpu'
    subprocess.run(cmd + ['-Wl,--wrap=bus_read_word,--wrap=bus_write_word'], cwd=build_dir, check=True)

if __name__ == '__main__':
    build(Path(sys.argv[1]))
