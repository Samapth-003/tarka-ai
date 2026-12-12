import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
from tarka import solve, rank, History
from tarka.decision import gate

def fixture(name):
    return json.loads((Path(__file__).parents[1]/"examples"/(name+".json")).read_text())

def eq():
    return dict(id="x",tool="equation",args=dict(a=2,b=3,c=9))

def task(*nodes):
    return dict(objective="test",steps=list(nodes))

class RuntimeTests(unittest.TestCase):
    def test_replan_and_layers(self):
        r=solve(fixture("task"))
        self.assertEqual(r["layers"],[["limit","route"],["compare"]])
        self.assertEqual(r["resources"]["tool_calls"],4)
        pick=r["trace"][-1]["result"]
        self.assertEqual(pick["selected"],["Aster"])
        self.assertTrue(pick["unstable"])
        self.assertEqual(pick["pareto"],["Aster","Birch"])
        self.assertEqual(pick["validation"][2]["status"],"blocked")
    def test_validation(self):
        for bad in [task(eq(),eq()),task(dict(eq(),tool="shell")),task(dict(eq(),after=["absent"])),
                    task(dict(eq(),after=["x"])),task(dict(eq(),fallback="shell")),
                    dict(task(eq()),budget=dict(workers=20)),dict(task(eq()),budget=dict(cost=-1)),
                    dict(fixture("task"),budget=dict(calls=1))]:
            with self.assertRaises(ValueError):
                solve(bad)
    def test_failure_stop(self):
        b=dict(eq(),id="b",after=["x"])
        self.assertEqual(solve(task(dict(eq(),args={}),b))["trace"][1]["status"],"skipped")
        self.assertEqual(solve(task(dict(eq(),args=dict(a=0,b=3,c=6)),b))["status"],"blocked")
        self.assertEqual(solve(task(dict(eq(),args=dict(a=0,b=3,c=3)),b))["status"],"unresolved")
        stop=Event()
        stop.set()
        self.assertEqual(solve(task(eq()),cancel=stop)["status"],"cancelled")
        with patch("tarka.runtime.monotonic",side_effect=[0.,10.,10.]):
            self.assertEqual(solve(task(eq()))["status"],"timeout")
    def test_history(self):
        with TemporaryDirectory() as d:
            db=Path(d)/"history.sqlite"
            first=History(db,"demo")
            r=solve(task(eq()),history=first)
            key=r["task_id"]
            self.assertEqual(first.get(key)[1],r)
            with self.assertRaises(LookupError):
                History(db,"other").get(key)
            next_run=first.replay(key,dict(objective="test",inputs=dict(x=dict(a=3,b=0,c=9))))
            self.assertEqual(next_run["prior_runs"],[key])
            self.assertEqual(next_run["trace"][0]["result"]["x"],"3")
            with self.assertRaises(ValueError):
                first.replay(key,dict(objective="test",inputs={}))
    def test_v2_evidence(self):
        r=fixture("checked")
        def check(key):
            return gate(dict(report=r,requirements=[dict(subject="Nova",claim_id=key)]))
        for k,y in [("c1","eligible"),("c2","needs_evidence"),("c3","needs_evidence"),
                    ("c4","blocked"),("absent","needs_evidence")]:
            self.assertEqual(check(k)["status"],y)
        self.assertTrue(check("c1")["checks"][0]["citations"][0]["location"])
        with self.assertRaises(ValueError):
            gate(dict(report=r,requirements=[dict(subject="Other",claim_id="c1")]))
        with self.assertRaises(ValueError):
            gate(dict(report=r,requirements=[dict(subject="Nova",claim_id="c1",expected={"value":"4"})]))
        r["verdicts"][0]["citations"][0]["calculation"]["result"]="1"
        with self.assertRaises(ValueError):
            check("c1")
    def test_missing_and_infeasible(self):
        d=dict(criteria=[dict(id="cost",direction="min",weight=1,max=5)],
               options=[dict(id="Aster",scores=dict(cost=3),required=["aster-cost"])])
        self.assertEqual(rank(d)["status"],"needs_evidence")
        self.assertEqual(rank(dict(d,report=fixture("verdicts")))["selected"],["Aster"])
        d["options"][0]["scores"]["cost"]=6
        self.assertEqual(rank(d)["status"],"infeasible")
        d["options"]=[dict(id=k,scores=dict(cost=5)) for k in ("A","B")]
        self.assertEqual(rank(d)["status"],"tied")
        d["criteria"][0]["weight"]=-1
        with self.assertRaises(ValueError):
            rank(d)

class RoutingTests(unittest.TestCase):
    def test_auto_and_abstention(self):
        report=solve(fixture("automatic"))
        self.assertEqual(report["routing"]["tool"],"equation")
        self.assertEqual(report["trace"][0]["result"]["x"],"5/2")
        with self.assertRaises(ValueError):
            solve(dict(objective="hello",arguments={}))
        with self.assertRaises(ValueError):
            solve(dict(fixture("automatic"),steps=[]))
        from tarka.routing import fit
        self.assertIn("sum",fit({"math":["sum my values"]})["math"])
