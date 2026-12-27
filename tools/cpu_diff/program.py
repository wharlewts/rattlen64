"""Synthetic register-only kernels. Terminate with a marker in t7."""
def prefix(gap=4, shift=0, fill=0):
    code = [0] * 32
    code[0] = 0x2408ffff
    if fill:
        code[1:3] = [0x3c0b8000,0xbd740000 | fill]
    start = 8 + shift
    code[start] = 0x40884800
    code[start+gap+1:start+gap+3] = [0x40096800,0x400a4800]
    return finish(code)

def finish(code):
    code[19:22] = [0x340f2718,0x1000ffff,0]
    return code

def words(code):
    return ''.join(f'{word:08x}\n' for word in code)

if __name__ == '__main__':
    print(words(prefix()), end='')
