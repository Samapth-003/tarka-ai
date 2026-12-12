"""Reproducible constructed math, logic, decision and orchestration tasks."""
from pathlib import Path
from fractions import Fraction
import json
from time import perf_counter
import tracemalloc
from statistics import mean,median
from copy import deepcopy
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from tarka import solve,rank
from tarka.algorithms import logic,equation,optimize,search
from tarka.decision import gate
from tarka.routing import route

def read(name):
    return json.loads((ROOT/name).read_text())

def score(items):
    return {"correct":sum(items),"n":len(items),"accuracy":mean(items)}

def benchmark(workers,replan=True):
    checks,latencies,attempts,recovery,bounds,order=[],[],[],[],[],[]
    for i in range(24):
        task=read("examples/task.json")
        task["budget"]["workers"]=workers
        cap=[6750,7000,7400,8000][i%4]
        task["steps"][0]["steps"][0]["args"]["c"]=cap*12
        if not replan:
            del task["steps"][0]["steps"][1]["fallback"]
        weights=[1,2,3][(i//4)%3]
        task["steps"][1]["args"]["criteria"][1]["weight"]=weights
        answer=([] if cap<6800 else ["Birch"] if cap<7200 or weights==1 else
                ["Aster","Birch"] if weights==2 else ["Aster"])
        start=perf_counter()
        result=solve(task)
        latencies.append((perf_counter()-start)*1000)
        attempts.append(result["resources"]["tool_calls"])
        order.append(result["layers"]==[["limit","route"],["compare"]])
        recovery.append(result["trace"][1]["status"]=="completed")
        outcome=result["trace"][-1]["result"]
        checks.append(outcome is not None and outcome["selected"]==answer)
        if outcome:
            bounds.append(all({"Aster":7200,"Birch":6800,"Cedar":8500}[x]<=cap for x in outcome["selected"]))
    return dict(task_accuracy=score(checks),plan_structure=score(order),recovery=score(recovery),
                constraint_compliance=score(bounds) if bounds else None,median_ms=median(latencies),
                mean_tool_calls=mean(attempts),tokens=0,external_cost=0)

def main():
    tests=read("datasets/routing_test.json")
    routed=[(x,y,route(x)["tool"]) for x,y in tests]
    math=[]
    logic_checks=[]
    for i in range(1,31):
        c=i*i-9
        ans=equation(dict(a=i,b=2,c=c))
        math.append(Fraction(ans["x"])==Fraction(c-2,i))
        d=dict(objective=[i,2],bounds=[[0,5],[0,5]],constraints=[dict(coefficients=[1,2],max=7)])
        oracle=max(i*x+2*y for x in range(6) for y in range(6) if x+2*y<=7)
        math.append(Fraction(optimize(d)["objective"])==oracle)
        facts=[["P0"]]+[["!P"+str(j),"P"+str(j+1)] for j in range(i%7+1)]
        key="P"+str(i%7+1)
        query=[key,"!"+key,"Y"][i%3]
        logic_checks.append(logic(dict(clauses=facts,query=query))["status"]==["entailed","refuted","undetermined"][i%3])
    report=read("examples/checked.json")
    trace=[]
    for k,s in [("c1","eligible"),("c2","needs_evidence"),("c4","blocked")]:
        check=gate(dict(report=report,requirements=[dict(claim_id=k,subject="Nova")]))
        refs=check["checks"][0]["citations"]
        trace.append(check["status"]==s and refs==next(v["citations"] for v in report["verdicts"] if v["claim_id"]==k))
    direct=[]
    for i in range(24):
        args=read("examples/task.json")["steps"][1]["args"]
        cap=[6750,7000,7400,8000][i%4]
        weight=[1,2,3][(i//4)%3]
        args["criteria"][0]["max"]=cap
        args["criteria"][1]["weight"]=weight
        answer=([] if cap<6800 else ["Birch"] if cap<7200 or weight==1 else
                ["Aster","Birch"] if weight==2 else ["Aster"])
        start=perf_counter()
        picked=rank(args)["selected"]
        direct.append((picked==answer,(perf_counter()-start)*1000))
    measurements=dict(routing=score([p==y for x,y,p in routed]),routing_errors=[row for row in routed if row[1]!=row[2]],
                      math=score(math),logic=score(logic_checks),evidence_checks=score(trace),
                      direct_rank_only=dict(quality=score([x for x,t in direct]),median_ms=median(t for x,t in direct)),
                      serial=benchmark(1),parallel=benchmark(3),no_replanning=benchmark(3,False))
    tracemalloc.start()
    solve(read("examples/task.json"))
    measurements["example_peak_python_bytes"]=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(json.dumps(measurements,indent=2))

if __name__=="__main__":
    main()
