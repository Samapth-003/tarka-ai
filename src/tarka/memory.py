"""Explicit local state with namespace isolation and revalidation on replay."""
import json
import sqlite3
import hashlib
from contextlib import closing
from .algorithms import identifier

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()

class History:
    def __init__(self,path,namespace):
        self.path=str(path)
        self.namespace=identifier(namespace)
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("""CREATE TABLE IF NOT EXISTS runs(
                namespace TEXT, task_id TEXT, objective TEXT, request TEXT, report TEXT,
                PRIMARY KEY(namespace,task_id))""")

    def save(self,request,report):
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("INSERT INTO runs VALUES (?,?,?,?,?)",
                        (self.namespace,report["task_id"],request["objective"],
                         json.dumps(request),json.dumps(report)))

    def get(self,task_id):
        with closing(sqlite3.connect(self.path)) as con:
            row=con.execute("SELECT request,report FROM runs WHERE namespace=? AND task_id=?",
                            (self.namespace,identifier(task_id))).fetchone()
        if not row:
            raise LookupError("Run not found.")
        return tuple(map(json.loads,row))

    def prior(self,objective):
        with closing(sqlite3.connect(self.path)) as con:
            return [r[0] for r in con.execute(
                "SELECT task_id FROM runs WHERE namespace=? AND objective=? ORDER BY rowid DESC LIMIT 5",
                (self.namespace,objective))]

    def replay(self,task_id,new_request):
        from .runtime import solve
        previous,_=self.get(task_id)
        if previous["objective"]!=new_request["objective"]:
            raise ValueError("Objective mismatch.")
        # Reuse topology only. Every operand, bound and citation is supplied afresh.
        steps=previous["steps"]
        if any("steps" in step for step in steps) or set(new_request["inputs"])!={s["id"] for s in steps}:
            raise ValueError("Replay requires a flat plan with a full set of fresh inputs.")
        return solve(dict(objective=previous["objective"],steps=[
            dict(s,args=new_request["inputs"][s["id"]]) for s in steps]),history=self)
