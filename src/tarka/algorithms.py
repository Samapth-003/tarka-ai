"""Bounded exact solvers and graph searches. Inputs are data, never executable strings."""
from fractions import Fraction as F
from itertools import product, combinations
from math import prod, log, sqrt
from heapq import heappop, heappush
import random
import re

def number(x):
    if type(x) not in (str,int) or not re.fullmatch(r"[+-]?\d{1,30}(?:\.\d{1,20}|/[1-9]\d{0,29})?",str(x)):
        raise ValueError("Expected small integers or exact decimals/fractions.")
    return F(x)

def array(xs,lo=1,hi=32):
    if not isinstance(xs,list) or not lo<=len(xs)<=hi:
        raise ValueError("Invalid list size.")
    return xs

def obj(x, keys):
    if not isinstance(x,dict) or set(x)-set(keys.split()):
        raise ValueError("Unsupported keys.")
    return x

def identifier(x):
    if not isinstance(x,str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}",x):
        raise ValueError("Invalid ID.")
    return x

def equation(d):
    """Solve ax+b=c exactly, including degenerate equations."""
    obj(d,"a b c")
    a,b,c=(number(d[k]) for k in "abc")
    if a==0:
        return {"status":"underdetermined" if b==c else "infeasible"}
    x=(c-b)/a
    return dict(status="solved",x=str(x),verified=a*x+b==c)

def arithmetic(d):
    obj(d,"op values")
    values=[number(x) for x in array(d["values"])]
    if d["op"]=="sum":
        result=sum(values)
    elif d["op"]=="product":
        result=prod(values)
    elif d["op"]=="ratio" and len(values)==2 and values[1]:
        result=values[0]/values[1]
    else:
        raise ValueError("Unsupported operation or undefined ratio.")
    return {"status":"solved","value":str(result)}

def bayes(d):
    obj(d,"prior likelihood alternative")
    p,t,f=(number(d[key]) for key in ("prior","likelihood","alternative"))
    if not all(0<=x<=1 for x in (p,t,f)):
        raise ValueError("Invalid probability.")
    den=p*t+(1-p)*f
    if not den:
        return {"status":"unresolved","reason":"Zero probability evidence."}
    return {"status":"solved","posterior":str(p*t/den),"marginal":str(den)}

def logic(d):
    """Finite propositional entailment with CNF premises and a single literal query."""
    obj(d,"clauses query")
    def literal(x):
        if not isinstance(x,str) or not re.fullmatch(r"!?[A-Za-z]\w{0,24}",x):
            raise ValueError("Invalid literal.")
        return x.lstrip("!"),not x.startswith("!")
    clauses=[[literal(x) for x in array(row,1,12)] for row in array(d["clauses"],0,32)]
    key,truth=literal(d["query"])
    names=sorted({k for row in clauses for k,_ in row}|{key})
    if len(names)>10:
        raise ValueError("Truth table limited to 10 variables.")
    witnesses={}
    for bits in product([False,True],repeat=len(names)):
        env=dict(zip(names,bits))
        if all(any(env[k]==v for k,v in row) for row in clauses):
            witnesses[str(env[key]==truth)]=env
            if len(witnesses)==2:
                break
    status=("infeasible" if not witnesses else "undetermined" if len(witnesses)==2 else
            "entailed" if "True" in witnesses else "refuted")
    return {"status":status,"witnesses":witnesses}

def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))

def intersection(rows):
    matrix=[[*a,b] for a,b in rows]
    for i in range(len(matrix)):
        pivot=next((j for j in range(i,len(rows)) if matrix[j][i]),None)
        if pivot is None:
            return None
        matrix[i],matrix[pivot]=matrix[pivot],matrix[i]
        matrix[i]=[x/matrix[i][i] for x in matrix[i]]
        for j in range(len(rows)):
            if j!=i:
                matrix[j]=[x-matrix[j][i]*y for x,y in zip(matrix[j],matrix[i])]
    return tuple(row[-1] for row in matrix)

def optimize(d):
    """Bounded LP vertices, integer enumeration, or first feasible constraint assignment."""
    obj(d,"objective bounds constraints mode sense")
    costs=[number(x) for x in array(d["objective"],1,6)]
    n=len(costs)
    bounds=[tuple(map(number,array(pair,2,2))) for pair in array(d["bounds"],n,n)]
    mode=d.get("mode","integer")
    sense=d.get("sense","max")
    if any(lo>hi for lo,hi in bounds) or mode not in ("integer","linear","feasible") or sense not in ("min","max"):
        raise ValueError("Invalid optimization problem.")
    rules=[]
    for row in array(d.get("constraints",[]),0,12):
        obj(row,"coefficients max")
        rules.append(([number(x) for x in array(row["coefficients"],n,n)],number(row["max"])))
    if mode=="linear":
        if n>3:
            raise ValueError("Linear optimization supports 1 to 3 variables.")
        for i,(lo,hi) in enumerate(bounds):
            axis=[F(int(i==j)) for j in range(n)]
            rules.extend([(axis,hi),([-x for x in axis],-lo)])
        candidates=(intersection(rows) for rows in combinations(rules,n))
    else:
        if any(x.denominator!=1 for pair in bounds for x in pair) or prod(hi-lo+1 for lo,hi in bounds)>10000:
            raise ValueError("Require integral bounds and at most 10000 assignments.")
        candidates=product(*(range(int(lo),int(hi)+1) for lo,hi in bounds))
    best,chosen,checked=None,None,0
    for point in candidates:
        checked+=1
        if point is None or any(dot(a,point)>b for a,b in rules):
            continue
        score=dot(point,costs)
        if best is None or (score>best if sense=="max" else score<best):
            best,chosen=score,point
        if mode=="feasible":
            break
    if chosen is None:
        return dict(status="infeasible",checked=checked)
    verified=(all(lo<=v<=hi for (lo,hi),v in zip(bounds,chosen)) and
              all(dot(a,chosen)<=b for a,b in rules) and dot(chosen,costs)==best)
    if not verified:
        return dict(status="unresolved",checked=checked)
    return dict(status="feasible" if mode=="feasible" else "optimal",assignment=list(map(str,chosen)),
                objective=str(best),checked=checked,verified=True)

def _rollouts(adj,src,dst,limit):
    """UCT over simple paths with uniform rollouts and inverse cost reward."""
    rng=random.Random(31)
    visits,values={},{}
    best=None
    for _ in range(limit):
        path=(src,)
        cost=F(0)
        tree=[path]
        expand=True
        while path[-1]!=dst:
            options=[(v,w) for v,w in adj[path[-1]] if v not in path]
            if not options:
                break
            missing=[(v,w) for v,w in options if path+(v,) not in visits]
            if not expand:
                v,w=rng.choice(options)
            elif missing:
                v,w=rng.choice(missing)
                tree.append(path+(v,))
                expand=False
            else:
                def uct(item):
                    child=path+(item[0],)
                    return values[child]/visits[child]+sqrt(2*log(visits[path])/visits[child])
                v,w=max(options,key=uct)
                tree.append(path+(v,))
            path+=(v,)
            cost+=w
        reached=path[-1]==dst
        if reached and (best is None or cost<best[0]):
            best=(cost,path)
        reward=1/(1+float(cost)) if reached else 0
        for node in tree:
            visits[node]=visits.get(node,0)+1
            values[node]=values.get(node,0)+reward
    return best

def search(d):
    obj(d,"edges start goal algorithm limit heuristic width")
    src,dst=identifier(d["start"]),identifier(d["goal"])
    adj={src:[],dst:[]}
    for row in array(d["edges"],0,128):
        a,b,w=array(row,3,3)
        a,b,w=identifier(a),identifier(b),number(w)
        if w<0:
            raise ValueError("Only nonnegative edge costs.")
        adj.setdefault(a,[]).append((b,w))
        adj.setdefault(b,[])
    alg=d.get("algorithm","astar")
    limit,width=d.get("limit",256),d.get("width",3)
    if alg not in ("bfs","dfs","astar","beam","mcts") or type(limit)!=int or not 1<=limit<=1000:
        raise ValueError("Invalid search settings.")
    if type(width)!=int or not 1<=width<=16 or len(adj)>64:
        raise ValueError("Graph or beam too large.")
    h={node:number(d.get("heuristic",{}).get(node,0)) for node in adj}
    if alg=="astar" and (h[dst]!=0 or any(h[a]>w+h[b] for a in adj for b,w in adj[a])):
        raise ValueError("Inconsistent A* heuristic.")
    if alg=="mcts":
        found=_rollouts(adj,src,dst,min(256,limit))
        return (dict(status="feasible",path=list(found[1]),cost=str(found[0]),optimality="unknown")
                if found else dict(status="unresolved"))
    frontier=[(h[src],F(0),(src,))]
    visited=set()
    for step in range(limit):
        if not frontier:
            break
        if alg=="astar":
            _,cost,path=heappop(frontier)
        else:
            _,cost,path=frontier.pop(-1 if alg=="dfs" else 0)
        node=path[-1]
        if node==dst:
            return dict(status="optimal" if alg=="astar" else "feasible",path=list(path),cost=str(cost),expanded=step)
        if node in visited:
            continue
        visited.add(node)
        for v,w in adj[node]:
            if v not in visited:
                entry=(cost+w+h[v],cost+w,path+(v,))
                if alg=="astar":
                    heappush(frontier,entry)
                else:
                    frontier.append(entry)
        if alg=="beam":
            frontier=sorted(frontier)[:width]
    return {"status":"unresolved" if frontier or alg=="beam" else "infeasible"}
