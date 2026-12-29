"""Independent arithmetic projection of the optional queue bit contracts."""
import unittest


def prefixes(depth):
    """Cover empty, all markers set, both alternating patterns and each single marker."""
    values = {0, (1 << depth) - 1}
    values.update(sum(1 << k for k in range(start,depth,2)) for start in (0,1))
    values.update(1 << k for k in range(depth))
    return sorted(values)


def decode(word, depth):
    return [(word >> k) & 1 for k in range(depth)]


def admit(word, depth, prior, first, second):
    batch = 2 if second in (39,41) else 1
    if prior + batch > 26:
        return word,depth
    packet = int(first == 41) | (int(second == 41) << 1)
    return word | ((packet << (depth % 32)) & 0xffffffff),depth + batch


class QueueBits(unittest.TestCase):
    def test_append_and_drain(self):
        # The list model remembers which commands should eventually raise MI.DP.
        # Compare that sequence with a u32 shift/OR projection and repeated pops.
        cases = 0
        for prior in range(27):
            for word in prefixes(prior):
                old = decode(word,prior)
                for popped in range(1+int(prior > 0)):
                    depth = prior - popped
                    for first in (39,41):
                        for second in (0,39,41):
                            got,count = admit(word >> popped,depth,prior,first,second)
                            want = old[popped:]
                            add = [first] if second == 0 else [first,second]
                            if prior + len(add) <= 26:
                                want.extend(int(op == 41) for op in add)
                            self.assertEqual(len(want),count)
                            self.assertLess(got,1 << count)
                            for full in want:
                                self.assertEqual(got & 1, full)
                                got >>= 1
                            self.assertEqual(got,0)
                            cases += 1
        self.assertEqual(cases,5394)

    def test_stale_markers(self):
        # A dirty zero-depth queue can turn a newly admitted Pipe into Full.
        self.assertEqual(admit(1,0,0,39,0),(1,1))
        self.assertEqual(admit(0,0,0,39,0),(0,1))

    def test_second_must_be_counted(self):
        # If Full is wrongly treated as a one-command batch, its extra bit
        # is not covered by the new depth. Pipe then Full is a witness.
        self.assertEqual(admit(0,0,0,39,41),(2,2))
        self.assertFalse(2 < (1 << 1))

    def test_annotation_only(self):
        import dp_queue as base
        patch = (base.HERE/"dp_queue_bits.patch").read_text()
        src,proof = patch.split("--- a/crates/n64/proofs/Lib.antt")
        self.assertEqual(sum(line.lstrip("+ ").startswith("ensures") for line in src.splitlines()
                             if line.startswith("+")),6)
        self.assertIn("dp-append x d n packet",proof)
        for hunk in src.split("@@\n")[1:]:
            lines = hunk.split("\n@@")[0].splitlines()
            old = "\n".join(s[1:] for s in lines if s.startswith("-"))
            new = "\n".join(s[1:] for s in lines if s.startswith("+"))
            new = new.replace("use bit_and, bit_or, ◌^◌","use bit_and, bit_or")
            self.assertEqual(base.executable(old+"\n"),base.executable(new+"\n"))
