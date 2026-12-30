"""Offline checks for the two independent Mupen64Plus interpreter sweeps."""
from collections import Counter
import json
import struct
import unittest
import zlib

import m64_compare as m
import run


def first_change(row):
    if row["status"] == "matched":
        return []
    return [[row["sequence"], *row["case"], row["expected"], row["observed"]]]


def validate_changes(group, changes):
    control, first, counts = run.GROUPS[group]
    ids = [control,*range(first,first+len(counts)-1)]
    keys = [(n,i) for n,count in zip(ids,counts,strict=True) for i in range(count)]
    previous = 0
    for seq, case, index, expected, value in changes:
        if not previous < seq <= len(keys) or keys[seq-1] != (case,index):
            raise ValueError("unexpected position")
        if run.EXPECTED[case,index] != expected or value == expected or not 0 <= value < 2**32:
            raise ValueError("unexpected difference")
        previous = seq
    return len(keys)


class Interpreter(unittest.TestCase):
    def test_receipts(self):
        def read(name):
            path = m.HERE / ("m64-"+name+".json")
            doc = json.loads(path.read_bytes())
            self.assertEqual(doc["worker_sha256"],m.digest(m.WORKER.read_bytes()))
            self.assertEqual(m.serialize(doc)+"\n",path.read_text())
            return doc
        first, full = read("first"),read("observe")
        self.assertEqual(first["core_sha256"],full["core_sha256"])
        self.assertTrue(full["observe"])
        # Archived Mupen64Plus receipts cover the original 49 platform groups
        # recorded prior to adding the extended functional probe packs.
        post_archive = {"next_alu64", "next_fpext", "next_tlbext", "next_rspvu", "next_silicon", "next_silicon2"}
        archived_groups = [g for g in run.PLATFORM if g not in post_archive]
        self.assertEqual(len(archived_groups), 49)
        names = [g+s for g in archived_groups for s in ("","-silent")]
        self.assertEqual([a["profile"] for a in first["rows"]],names)
        by_name = {a["profile"]:a for a in first["rows"]}
        self.assertEqual(Counter(a["status"] for a in first["rows"]),
                         {"matched":34,"different":60,"index-stop":2,"worker-error":2})
        for row in first["rows"]+full["rows"]:
            self.assertRegex(row["rom_sha256"],"^[0-9a-f]{64}$")
        for suffix in ("","-silent"):
            self.assertEqual(by_name["next_cpu"+suffix]["status"],"index-stop")
            self.assertEqual(by_name["next_sp"+suffix]["status"],"worker-error")
        expected = [n for n in names if n.removesuffix("-silent") not in ("next_cpu","next_sp")]
        self.assertEqual([a["profile"] for a in full["rows"]],expected)
        total = differences = 0
        for row in full["rows"]:
            name = row["profile"]
            group = name.removesuffix("-silent")
            other = by_name[name]
            if name == "next_line-silent":
                self.assertEqual(row["status"],"invalid-block")
                self.assertEqual(first_change(other),[[1,1260,0,0x4c4e3031,3]])
                continue
            self.assertEqual(row["status"],"complete")
            self.assertEqual(row["records"],validate_changes(group,row["changes"]))
            self.assertEqual(first_change(other),row["changes"][:1])
            if other["status"]=="matched":
                self.assertEqual(other["records"],row["records"])
            total += row["records"]
            differences += len(row["changes"])
        self.assertEqual((total,differences),(8667,2408))
        for normal, silent in zip(full["rows"][::2],full["rows"][1::2],strict=True):
            if normal["profile"]!="next_line":
                self.assertEqual(normal["changes"],silent["changes"])

    def test_corruption_and_nonce_are_never_differences(self):
        nonce = 91
        header = struct.pack(">3IQ7I",0x4e363450,1,96,nonce,0,8<<20,1,0,2,0,0)
        row = struct.pack(">8IQ",1,1083,0,1,run.EXPECTED[1083,0],7,0,0,nonce)
        body = header+row+b"END!"
        blob = body+zlib.crc32(body).to_bytes(4,"big")
        def score(n,data):
            return m.classify("next_rg",n,dict(status="block",data=data.hex()))["status"]
        self.assertEqual(score(nonce,blob),"different")
        for n,b in [(nonce+1,blob),(nonce,blob[:-4]+bytes(4)),(nonce,blob[:-1])]:
            self.assertEqual(score(n,b),"invalid-block")

    def test_layout_refuses_wrong_detector(self):
        image = bytearray(0x101000)
        image[:4] = bytes.fromhex("80371240")
        image[8:12] = bytes.fromhex("80000400")
        image[0x1274:0x127c] = bytes.fromhex("0800019d00000000")
        symbols = dict(probe_emux_detect=0x80001000,g_n64p_words=0x80003000)
        image[0x1c00:0x1c10] = bytes.fromhex("240800004280006003e0000801001025")
        self.assertEqual(m.layout(image,symbols),(0x80001004,0x80003000))
        for position in [0,8,0x1274,0x1c03,0x1c07,0x1c0f]:
            invalid = image.copy()
            invalid[position] ^= 1
            with self.assertRaises(ValueError):
                m.layout(invalid,symbols)

    def test_changed_sequences(self):
        for changes in ([[1,1083,0,0,1]], [[1,1083,0,run.EXPECTED[1083,0],7]]*2,
                        [[1,1083,1,0,7]], [[1,1083,0,run.EXPECTED[1083,0],2**32]]):
            with self.assertRaises(ValueError):
                validate_changes("next_rg",changes)
