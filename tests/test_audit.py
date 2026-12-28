import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CLI = Path(__file__).resolve().parents[1]/".agents/skills/assertion-vacuity-evidence-audit/scripts/audit.py"
spec = importlib.util.spec_from_file_location("audit_helper", CLI)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def oracle(pairs):
    # Count by set partitions, not the helper's branch logic.
    true = {i for i,(a,c) in enumerate(pairs) if a is True}
    false = {i for i,(a,c) in enumerate(pairs) if a is False}
    yes = {i for i,(a,c) in enumerate(pairs) if c is True}
    no = {i for i,(a,c) in enumerate(pairs) if c is False}
    known = (true & yes) | (true & no) | false
    vac = ("nonvacuous" if true else "zero_samples" if not pairs else
           "vacuous" if len(false)==len(pairs) else "indeterminate")
    return {"samples":len(pairs),"opportunities":len(true),"passed":len(true & yes),
            "failed":len(true & no),"unknown":len(pairs)-len(known),"inactive":len(false),"vacuity":vac}


def property_(pairs, required=False, ident="p"):
    return dict(id=ident, require_nonvacuous=required,
                samples=[dict(antecedent=a, consequent=c) for a,c in pairs], claims=oracle(pairs))


def doc(*props):
    return dict(schema_version=1,properties=list(props))


class TestAudit(unittest.TestCase):
    def invoke(self, value=None, raw=None):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"evidence.json"
            p.write_bytes(raw if raw is not None else json.dumps(value).encode())
            proc=subprocess.run([sys.executable,str(CLI),str(p)],capture_output=True,text=True,timeout=5)
            self.assertEqual(proc.stderr,"")
            return proc.returncode,json.loads(proc.stdout)

    def invalid(self, value=None, raw=None):
        rc,out=self.invoke(value,raw)
        self.assertEqual((rc,out["status"]),(3,"INVALID"))

    def test_truth_table(self):
        pairs=list(itertools.product((True,False,None),repeat=2))
        for a,c in pairs:
            with self.subTest(a=a,c=c):
                rc,out=self.invoke(doc(property_([(a,c)])))
                self.assertEqual(out["properties"][0]["counts"],oracle([(a,c)]))
                self.assertEqual(rc,1 if a is True and c is False else 2 if a is None or (a is True and c is None) else 0)

    def test_seeded_oracle(self):
        rng=random.Random(74129)
        ps=[]
        expected=[]
        for i in range(128):
            pairs=[(rng.choice([True,False,None]),rng.choice([True,False,None])) for _ in range(rng.randrange(0,60))]
            p=property_(pairs,bool(i%2),f"p{i}")
            ps.append(p)
            expected.append(oracle(pairs))
        rc,out=self.invoke(doc(*ps))
        self.assertEqual(rc,1)
        self.assertEqual([p["counts"] for p in out["properties"]],expected)

    def test_complete_pass(self):
        rc,out=self.invoke(doc(property_([(True,True),(False,None)],True)))
        self.assertEqual((rc,out["status"]),(0,"PASS"))

    def test_zero_samples_optional(self):
        rc,out=self.invoke(doc(property_([])))
        self.assertEqual((rc,out["properties"][0]["counts"]["vacuity"]),(2,"zero_samples"))

    def test_zero_samples_required(self):
        self.assertEqual(self.invoke(doc(property_([],True)))[0],1)

    def test_vacuous_optional(self):
        self.assertEqual(self.invoke(doc(property_([(False,None)])))[0],0)

    def test_vacuous_required(self):
        self.assertEqual(self.invoke(doc(property_([(False,None)],True)))[0],1)

    def test_indeterminate_required(self):
        rc,out=self.invoke(doc(property_([(None,True)],True)))
        self.assertEqual((rc,out["properties"][0]["counts"]["vacuity"]),(2,"indeterminate"))

    def test_unknown_consequent_opportunity(self):
        rc,out=self.invoke(doc(property_([(True,None)],True)))
        self.assertEqual((rc,out["properties"][0]["counts"]["opportunities"]),(2,1))

    def test_missing_claim_object(self):
        p=property_([(True,True)])
        del p["claims"]
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,len(out["properties"][0]["missing_claims"])),(2,7))

    def test_missing_claim_field(self):
        p=property_([(True,True)])
        del p["claims"]["passed"]
        self.assertEqual(self.invoke(doc(p))[1]["properties"][0]["missing_claims"],["passed"])

    def test_contradiction(self):
        p=property_([(False,False)])
        p["claims"]["passed"]=1
        rc,out=self.invoke(doc(p))
        self.assertEqual((rc,out["properties"][0]["contradictions"]),
                         (1,[{"field":"passed","claimed":1,"observed":0}]))

    def test_known_failure_over_review(self):
        p=property_([(True,False),(None,None)])
        del p["claims"]
        self.assertEqual(self.invoke(doc(p))[0],1)

    def test_aggregate(self):
        self.assertEqual(self.invoke(doc(property_([(True,True)],ident="a"),property_([],ident="b")))[0],2)
        self.assertEqual(self.invoke(doc(property_([],ident="a"),property_([(True,False)],ident="b")))[0],1)

    def test_duplicate_ids(self):
        self.invalid(doc(property_([]),property_([])))

    def test_duplicate_keys(self):
        self.invalid(raw=b'{"schema_version":1,"schema_version":1,"properties":[]}')

    def test_nested_duplicate_keys(self):
        self.invalid(raw=b'{"schema_version":1,"properties":[{"id":"a","require_nonvacuous":false,"samples":[{"antecedent":true,"antecedent":false,"consequent":true}]}]}')

    def test_version_boolean(self):
        value=doc(property_([])); value["schema_version"]=True; self.invalid(value)

    def test_unknown_field(self):
        value=doc(property_([])); value["extra"]=0; self.invalid(value)

    def test_bad_property_id(self):
        self.invalid(doc(property_([],ident="2p")))

    def test_bad_sample_type(self):
        p=property_([(True,True)]); p["samples"][0]["antecedent"]=1; self.invalid(doc(p))

    def test_bad_count_boolean(self):
        p=property_([]); p["claims"]["failed"]=False; self.invalid(doc(p))

    def test_bad_count_negative(self):
        p=property_([]); p["claims"]["failed"]=-1; self.invalid(doc(p))

    def test_bad_count_too_large(self):
        p=property_([]); p["claims"]["failed"]=10001; self.invalid(doc(p))

    def test_bad_vacuity(self):
        p=property_([]); p["claims"]["vacuity"]="unknown"; self.invalid(doc(p))

    def test_bad_requirement(self):
        p=property_([]); p["require_nonvacuous"]=1; self.invalid(doc(p))

    def test_null_claim_object(self):
        p=property_([]); p["claims"]=None; self.invalid(doc(p))

    def test_unknown_claim_field(self):
        p=property_([]); p["claims"]["extra"]=0; self.invalid(doc(p))

    def test_empty_properties(self):
        self.invalid(doc())

    def test_too_many_properties(self):
        self.invalid(doc(*(property_([],ident=f"p{i}") for i in range(129))))

    def test_too_many_rows(self):
        self.invalid(doc(property_([(False,True)]*10001)))

    def test_float(self):
        self.invalid(raw=b'{"schema_version":1.0,"properties":[]}')

    def test_nan(self):
        self.invalid(raw=b'{"schema_version":NaN,"properties":[]}')

    def test_huge_integer(self):
        self.invalid(raw=b'{"schema_version":12345678901234567890,"properties":[]}')

    def test_invalid_utf8(self):
        self.invalid(raw=b'\xff')

    def test_deep_json(self):
        self.invalid(raw=b'['*2000+b']'*2000)

    def test_oversize(self):
        self.invalid(raw=b' '*((1<<20)+1))

    def test_symlink_fifo_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder); f=d/"input.json"; f.write_text("{}")
            s=d/"link"; s.symlink_to(f)
            q=d/"fifo"; os.mkfifo(q)
            for path in (s,q,d):
                with self.subTest(path=path):
                    proc=subprocess.run([sys.executable,str(CLI),str(path)],capture_output=True,timeout=3)
                    self.assertEqual(proc.returncode,3)

    def test_file_changed_before_open(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"input.json"; f.write_text("{}")
            original=os.open
            def changing(path,*args):
                f.write_text('{"changed":1}')
                return original(path,*args)
            with patch.object(helper.os,"open",changing):
                with self.assertRaisesRegex(helper.Invalid,"before open"):
                    helper.read_stable(f)

    def test_file_changed_during_read(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"input.json"; f.write_text("{}")
            original=os.read
            changed=False
            def changing(fd,n):
                nonlocal changed
                if not changed:
                    changed=True
                    f.write_text('{"changed":1}')
                return original(fd,n)
            with patch.object(helper.os,"read",changing):
                with self.assertRaisesRegex(helper.Invalid,"during read"):
                    helper.read_stable(f)

    def test_path_replaced_after_read(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"input.json"; f.write_text("{}")
            temp=Path(folder)/"new"; temp.write_text("{}")
            original=os.read
            def changing(fd,n):
                chunk=original(fd,n)
                if chunk==b"":
                    os.replace(temp,f)
                return chunk
            with patch.object(helper.os,"read",changing):
                with self.assertRaisesRegex(helper.Invalid,"during read"):
                    helper.read_stable(f)


if __name__ == "__main__":
    unittest.main()
