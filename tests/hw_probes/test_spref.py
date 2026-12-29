"""Offline checks for the pre-loop reference and both transport controls."""
import unittest

from audit_pair import digest
import check_spref as check
import gen_spref
import spref as ref
import spref_model as model


class ReferenceTests(unittest.TestCase):
    def test_linked_words(self):
        for i in range(0,16,2):
            a, b = check.Checker(i), check.Checker(i+1)
            prefix = bytes(0x290)
            check.matched(prefix+a.KERNEL,prefix+b.KERNEL)
            dis = f"80000690 <probe_spref>:\n{check.check_repeat.END:08x} <probe_spref_end>:"
            for j, c in enumerate((a,b)):
                self.assertIn("jal   .Lreference",gen_spref.assembly(i+j))
                c.check_image(dis,bytes(0x1290)+c.KERNEL)
            for pc in (*check.LOADS,0x80001788,0x8000188C):
                bad = bytearray(prefix+b.KERNEL)
                bad[pc-0x80000400+3] ^= 1
                with self.assertRaises(ValueError):
                    b.check_image(dis,bytes(0x1000)+bad)
                if pc not in check.LOADS:
                    with self.assertRaises(ValueError):
                        check.matched(prefix+a.KERNEL,bad)

    def test_cleanup(self):
        tables = ref.run.GROUPS, ref.run.CHECKPOINTS, ref.run.EXPECTED, ref.physical.CHECKS
        before = [t.copy() for t in tables]
        with self.assertRaisesRegex(ValueError,"nested|collision"):
            with ref.registered():
                for i,g in enumerate(ref.GROUPS):
                    cases = ref.physical.cases(g,True)
                    self.assertEqual(128,len(cases))
                    self.assertEqual(i>=8,"--followup" in cases[0]["replay_cmd"])
                with ref.registered():
                    self.fail()
        self.assertEqual(before,list(tables))

    def test_reference(self):
        self.assertEqual([ref.prediction(i) for i in range(6)], [
            ((13,13,12),(17,17)), ((13,13,12),(17,17)), ((12,14,13),(17,18)),
            ((13,13,13),(17,17)), ((12,13,13),(17,17)), ((13,13,13),(17,18))])
        raw = [2**32-1,2**24-1,12,16,25,33,37]
        self.assertEqual(ref.reference(raw,False)["classes"],[0,1])
        raw[3] = 2**24-1
        self.assertFalse(ref.reference(raw,False)["valid"])
        raw[1::2] = [128]*3
        self.assertTrue(ref.reference(raw,True)["valid"])
        raw[1] ^= 1
        self.assertFalse(ref.reference(raw,True)["valid"])
        raw[0] = -1
        with self.assertRaises(ValueError):
            ref.reference(raw,False)

    def test_control_and_held(self):
        (header,first,_), words = ref.layout(0)
        obs = ref.decode(0,words)
        self.assertIn(2,obs["bad_controls"])
        self.assertFalse(obs["reference"]["valid"])
        words[first,0] ^= 1
        self.assertEqual(ref.decode(0,words)["bad_context"],[0])
        del words[header,4]
        with self.assertRaises(ValueError):
            ref.decode(0,words)
        samples = []
        for i in range(1,4):
            data = {**obs,"observations":obs["observations"].copy()}
            if i==2:
                data["observations"][0] ^= 1024
            if i==3:
                data["observations"][1] ^= 1024
            samples.append(((0,0,False,i,False),data))
        self.assertEqual(model.held(samples,True)["total"],dict(correct=94,mixed=1,wrong=1))

    def test_models(self):
        files = [(model.RECEIPT,"302eba612fc90dc94bf2c2b82604afbf6740e373fe3252811e9d73fe1cec3074"),
                 (model.FOLLOWUP,"d4154e85d3381f657578ce7d220ac80c04ac25e1377b74b0c1c915376ec1a037")]
        for file, h in files:
            self.assertEqual(h,digest(file.read_bytes()))
            report = model.read(file)
            result = model.score(report)
            self.assertFalse(result["advance"])
            self.assertEqual(1,result["split_count_keys"])
            groups = result["observations"]
            self.assertEqual(23040,sum(v["words"] for v in groups.values()))
            self.assertEqual(0,sum(v["rule_errors"] for v in groups.values()))
            self.assertEqual([1696,1984],[groups[k]["old"] for k in ("18-ack","18-assert")])
            if file==model.RECEIPT:
                self.assertEqual(14,result["eligible"])
                self.assertNotIn("both",result)
                for key,values in (("count",[17,20,13]),("trace",[28,26,28])):
                    self.assertEqual(values,[result["failures"][p][key] for p in ref.PHASES])
            else:
                self.assertEqual(96,result["eligible"])
                for k in ("count","both"):
                    self.assertEqual(dict(correct=3744,unseen=864),result[k]["total"])
            report["runs"][0]["raw"][0] ^= 1
            with self.assertRaises(ValueError):
                model.score(report)

    def test_negative_control(self):
        q = model.queue
        for v in q.score(model.read(q.RECEIPT)).values():
            self.assertEqual(38,v["counts"]["shared"])
            self.assertEqual([["t1:tail",2,"t2:tail",3,[[2841,8],[2842,4],[2842,5]]]],
                             v["full_legs"]["equal"])
