"""Bounded, dependency-aware deterministic agents. No dynamic imports or shell actions."""
from concurrent.futures import ThreadPoolExecutor, wait
from graphlib import TopologicalSorter
from time import monotonic
from uuid import uuid4
from .routing import route
import json
from . import algorithms as a
from .decision import gate,rank
from .memory import fingerprint
from .reason import _text

TOOLS={"equation":("mathematics",a.equation),"arithmetic":("mathematics",a.arithmetic),
       "optimize":("mathematics",a.optimize),"logic":("logic",a.logic),"search":("planner",a.search),
       "bayes":("risk",a.bayes),"verify":("verification",gate),"rank":("decision",rank)}
PENDING={"needs_evidence","unresolved","underdetermined","undetermined","tied"}
BLOCKED={"infeasible","blocked","refuted"}

def _walk(value,visit,depth=0):
    if depth>18:
        raise ValueError("Input too deep.")
    if isinstance(value,dict):
        if "$ref" in value:
            a.obj(value,"$ref field")
            return visit(a.identifier(value["$ref"]),a.identifier(value["field"]))
        return {k:_walk(v,visit,depth+1) for k,v in value.items()}
    if isinstance(value,list):
        return [_walk(v,visit,depth+1) for v in value]
    return value

def plan(steps):
    flat={}
    def flatten(nodes,depth=0):
        if depth>3:
            raise ValueError("Task hierarchy too deep.")
        for node in a.array(nodes,1,24):
            if "steps" in node:
                a.obj(node,"label steps")
                _text(node,"label")
                flatten(node["steps"],depth+1)
                continue
            a.obj(node,"id tool args after fallback")
            key=a.identifier(node["id"])
            tool=a.identifier(node["tool"])
            if key in flat or len(flat)>=24 or tool not in TOOLS or not isinstance(node["args"],dict):
                raise ValueError("Unknown tool, duplicate step, invalid arguments or step limit.")
            if "fallback" in node and (tool!="search" or node["fallback"]!="astar"):
                raise ValueError("Only search can replan to exact A*.")
            deps={a.identifier(k) for k in a.array(node.get("after",[]),0,24)}
            _walk(node["args"],lambda k,f:deps.add(k))
            flat[key]=dict(node,after=sorted(deps))
    flatten(steps)
    graph={k:set(s["after"]) for k,s in flat.items()}
    if any(set(v)-graph.keys() for v in graph.values()):
        raise ValueError("Unknown dependency.")
    sorter=TopologicalSorter(graph)
    sorter.prepare()
    layers=[]
    while sorter.is_active():
        ready=sorter.get_ready()
        layers.append(list(ready))
        sorter.done(*ready)
    return flat,layers

def _execute(node,results,deadline,stop):
    started=monotonic()
    name=node["tool"]
    role,tool=TOOLS[name]
    events=[]
    def read(k,field):
        value=results[k]["result"][field]
        if type(value) not in (int,str,bool):
            raise ValueError("References must point to scalar outputs.")
        return value
    def finished(status,result=None,error=None):
        return dict(id=node["id"],role=role,tool=name,status=status,result=result,
                    attempts=events,error=error,duration_ms=round(1000*(monotonic()-started),3))
    try:
        args=_walk(node["args"],read)
        for attempt in range(2 if "fallback" in node else 1):
            if stop and stop.is_set():
                return finished("cancelled")
            if monotonic()>=deadline:
                return finished("timeout")
            if attempt:
                args=dict(args,algorithm="astar",limit=512,heuristic={})
            result=tool(args)
            events.append(dict(algorithm=args.get("algorithm","astar") if name=="search" else name,
                               status=result["status"]))
            if result["status"]!="unresolved":
                break
        if stop and stop.is_set():
            return finished("cancelled")
        if monotonic()>deadline:
            return finished("timeout")
        if len(json.dumps(result,allow_nan=False))>500000:
            return finished("failed",error="Output budget exceeded.")
        state=result["status"]
        status="blocked" if state in BLOCKED else "unresolved" if state in PENDING else "completed"
        return finished(status,result)
    except (TypeError,ValueError,ArithmeticError,KeyError,AttributeError,IndexError) as e:
        return finished("failed",error=type(e).__name__+" in "+name+" arguments or dependency output")

def solve(task, *, history=None, cancel=None):
    start=monotonic()
    a.obj(task,"objective steps budget arguments")
    objective=_text(task,"objective")
    if len(objective)>1500 or len(json.dumps(task,allow_nan=False))>512000:
        raise ValueError("Task exceeds limits.")
    budget=a.obj(task.get("budget",{}),"workers timeout_ms calls tokens cost")
    workers,timeout,calls=(budget.get(k,v) for k,v in (("workers",4),("timeout_ms",5000),("calls",32)))
    for x,m in ((workers,4),(timeout,30000),(calls,48)):
        if type(x)!=int or not 1<=x<=m:
            raise ValueError("Invalid runtime budget.")
    for key in ("tokens","cost"):
        if a.number(budget.get(key,0))<0:
            raise ValueError("Cost and token budgets must be nonnegative.")
    routing=None
    if "arguments" in task:
        if "steps" in task or history:
            raise ValueError("Use explicit plans for stored workflows.")
        routing=route(objective)
        if routing["tool"] is None:
            raise ValueError("Ambiguous objective. Provide explicit steps.")
        nodes,layers=plan([dict(id="goal",tool=routing["tool"],args=task["arguments"])])
    else:
        nodes,layers=plan(task["steps"])
    if len(nodes)+sum("fallback" in s for s in nodes.values())>calls:
        raise ValueError("Insufficient tool budget including fallback reservations.")
    deadline=start+timeout/1000
    prior=history.prior(objective) if history else []
    results={}
    def skip(key,status):
        return dict(id=key,status=status,tool=nodes[key]["tool"],result=None,error=status,attempts=[])
    pool=ThreadPoolExecutor(max_workers=workers)
    try:
        for layer in layers:
            jobs={}
            snapshot=results.copy()
            for key in layer:
                node=nodes[key]
                if cancel and cancel.is_set():
                    results[key]=skip(key,"cancelled")
                elif monotonic()>=deadline:
                    results[key]=skip(key,"timeout")
                elif any(results[k]["status"]!="completed" for k in node["after"]):
                    results[key]=skip(key,"skipped")
                else:
                    jobs[key]=pool.submit(_execute,node,snapshot,deadline,cancel)
            if jobs:
                done,_=wait(jobs.values(),timeout=max(0,deadline-monotonic()))
                for key,future in jobs.items():
                    if future in done:
                        results[key]=future.result()
                    else:
                        future.cancel()
                        results[key]=skip(key,"timeout")
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    states={r["status"] for r in results.values()}
    status=next(x for x in ("cancelled","timeout","failed","blocked","unresolved","completed") if x in states)
    leaves=set(nodes)-{k for n in nodes.values() for k in n["after"]}
    report=dict(kind="tarka_execution",schema_version=2,task_id=uuid4().hex,objective=objective,status=status,
                request_sha256=fingerprint(task),prior_runs=prior,dependencies={k:n["after"] for k,n in nodes.items()},
                routing=routing,layers=layers,trace=list(results.values()),terminal_steps=sorted(leaves),
                constraints={k:{f:v for f,v in node["args"].items() if f in ("bounds","constraints","criteria","requirements")}
                             for k,node in nodes.items()},
                errors=[dict(id=k,error=v["error"]) for k,v in results.items() if v["error"]],
                resources=dict(tool_calls=sum(len(r["attempts"]) for r in results.values()),tokens=0,
                               external_cost=0,duration_ms=round(1000*(monotonic()-start),3)),
                versions={"tarka":"0.3.0","runtime":"bounded-dag-1"},
                limitations=["Deterministic tools only. Deadlines stop scheduling and discard late work."])
    if history:
        history.save(task,report)
    return report
