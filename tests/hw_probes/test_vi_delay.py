"""Exercise linked guest control flow separately from the model service recurrence."""
from copy import deepcopy
from itertools import product
from struct import unpack
import unittest

from check_vi_delay import BASE,CLEAR,GATE,JUMP,gate,kernel
from vi_delay import ARMS,PLAN,service,shift
from vi_delay_check import RESULT,verify


def walk(words,ra,reset,arm):
    """Small o32 interpreter restricted to this gate. Includes branch delay slots."""
    regs = [0]*32
    regs[31] = ra
    memory = {0xa4000008: (reset<<8)|0x12340056, 0xb3f00fc8: arm}
    pc,npc = GATE,GATE+4
    path,reads = [],[]
    while pc != CLEAR:
        if len(path) >= 32 or pc < GATE or pc % 4:
            raise ValueError("bad path")
        path.append(pc)
        w = words[(pc-GATE)//4]
        op,rs,rt,rd = w>>26,w>>21&31,w>>16&31,w>>11&31
        a,b,imm = regs[rs],regs[rt],w&65535
        s = (imm^32768)-32768
        nextpc = npc+4
        if op in (4,5):
            if (a == b) == (op == 4):
                nextpc = pc+4+4*s
        elif op == 35:
            reads.append((a+s)&0xffffffff)
            regs[rt] = memory[reads[-1]]
        elif op == 9:
            regs[rt] = (a+s)&0xffffffff
        elif op in (12,14,15):
            regs[rt] = {12:a&imm,14:a^imm,15:imm<<16}[op]
        elif op == 0 and w&63 == 8:
            nextpc = a
        elif op == 0:
            n = w>>6&31
            regs[rd] = {0:b<<n,2:b>>n,35:a-b,37:a|b}[w&63]&0xffffffff
        else:
            raise ValueError("unknown gate opcode")
        regs[0] = 0
        pc,npc = npc,nextpc
    return path,reads,regs


class GuestDelay(unittest.TestCase):
    def test_gate(self):
        body = kernel("240")
        returns = [BASE+i+8 for i in range(0,len(body),4)
                   if body[i:i+4] == bytes.fromhex("0c0002f7")]
        self.assertEqual(len(returns),16)
        words = unpack(">31I",gate())
        for i,reset,arm in product(range(16),(0,1,2,255),(*ARMS,0xffffffff)):
            path,reads,regs = walk(words,returns[i],reset,arm)
            active = i == 4 and reset == 1
            self.assertEqual(reads,([] if i != 4 else [0xa4000008])+([0xb3f00fc8] if active else []))
            self.assertEqual(len(path),28+arm%4 if active else 12 if i==4 else 4)
            if active:
                self.assertEqual(regs[26:28],[0,0])
                self.assertEqual({pc//32 for pc in path[24:]},{JUMP//32})
                self.assertEqual(path[-2:], [0x80000df4,0x80000df8])

    def test_rebase(self):
        seed = [12,-9,108,257,-21040,4,-270,6,91,0]
        self.assertEqual(shift(seed,1),[0,-27,90,257,-21058,4,-288,6,97,0])
        self.assertEqual(shift(seed,4),seed)
        for bad in (True,5,-1):
            with self.assertRaises(ValueError):
                shift(seed,bad)

    def test_refresh_tie(self):
        pair = service.loads.read(PLAN)["targets"]["10-vi_delay-silent"][:2]
        plain,late = [list(service.stream(service.Service(r["observed"][0]))) for r in pair]
        for rows,delta in ((plain,-18),(late,0)):
            (tick,bus,_,_,line,slot),_,_ = rows[131]
            due = max(bus,service.ceil9(line+service.OFFSETS[slot]))
            self.assertEqual(service.ceil9(tick)+54-due,delta)
        self.assertEqual(plain[131][2],(0,0,0,0))
        self.assertEqual(late[131][2],(486,99,0,3))
        self.assertEqual(plain[132][2],(135,99,0,6))
        self.assertEqual(late[132][2],(0,0,0,6))
        before,after = (service.totals([r[2] for r in rows[1::2]]) for rows in (plain,late))
        self.assertEqual([b-a for a,b in zip(before,after,strict=True)],[657,0,0,33])

    def test_panel(self):
        plan = service.loads.read(PLAN)
        panel = service.loads.read(RESULT)
        verify(plan,panel)
        for field in ("prefix","observed","entry","early","primer"):
            changed = deepcopy(panel)
            changed["observations"]["10-vi_delay-silent"][0][1][field] = None
            with self.assertRaises(ValueError):
                verify(plan,changed)


if __name__ == "__main__":
    unittest.main()
