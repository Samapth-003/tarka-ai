"""V2 evidence gate, Pareto comparison and sensitivity analysis."""
from operator import ge, gt, le, lt
from .algorithms import number, obj, array, identifier, F
from .reason import _index_verdicts, _text

def index(report):
    if report is None:
        return {}
    if not isinstance(report,dict):
        raise ValueError("Invalid report.")
    if type(report.get("schema_version"))!=int or report.get("kind")!="pramaan_verdicts":
        raise ValueError("Expected a PRAMAAN report.")
    if report["schema_version"]==1:
        data=_index_verdicts(report)
        for item in data.values():
            if any("observed_value" not in c or not c.get("location") for c in item["citations"]):
                raise ValueError("V2 needs a located, measured v1 observation.")
        return data
    if report["schema_version"]!=2:
        raise ValueError("Unknown report schema.")
    result={}
    threshold=report["min_sources"]
    if type(threshold)!=int or not 1<=threshold<=10:
        raise ValueError("Invalid source limit.")
    for row in array(report["verdicts"],1,40):
        key=identifier(row["claim_id"])
        if key in result:
            raise ValueError("Duplicate verdict.")
        refs=array(row["citations"],0,128)
        claim=row["claim"]
        sides=set()
        clusters=set()
        for ref in refs:
            for k in ("quote","url","source_id","cluster"):
                _text(ref,k)
            if not ref.get("location") or ref["time_status"] not in ("active","undated_query"):
                raise ValueError("Inactive or unlocated evidence.")
            sides.add(ref["relation"])
            clusters.add(ref["cluster"])
            if claim["category"]=="numeric":
                calc=ref["calculation"]
                x,target,tol=map(number,[calc["result"],claim["value"],claim.get("tolerance","0")])
                op=claim["operator"]
                if tol<0 or (tol and op!="eq") or calc["unit"]!=claim["unit"] or calc["target"]!=claim["value"]:
                    raise ValueError("Inconsistent numerical evidence.")
                ok=abs(x-target)<=tol if op=="eq" else {"gte":ge,"gt":gt,"lt":lt,"lte":le}[op](x,target)
            elif claim["category"]=="relation" and ref["nli"]["label"] in ("entailment","contradiction"):
                ok=ref["nli"]["label"]=="entailment"
            else:
                raise ValueError("Unsupported evidence.")
            if ref["relation"]!=("supports" if ok else "contradicts"):
                raise ValueError("Invalid cited comparison.")
        status={"SUPPORTED":"supported","REFUTED":"contradicted","CONFLICTING_EVIDENCE":"conflicting",
                "OUTDATED":"outdated","NOT_VERIFIABLE":"not_verifiable","PARTIALLY_SUPPORTED":"partial",
                "INSUFFICIENT_EVIDENCE":"insufficient"}[row["verdict"]]
        if status in ("supported","contradicted"):
            expected="supports" if status=="supported" else "contradicts"
            if sides!={expected} or len(clusters)<threshold:
                raise ValueError("Decisive status lacks evidence.")
        if status=="conflicting" and sides!={"supports","contradicts"}:
            raise ValueError("Conflict lacks opposing evidence.")
        result[key]={"status":status,"claim":claim,"citations":refs}
    return result

def gate(d):
    obj(d,"report requirements")
    return _check(d["requirements"],index(d.get("report")))

def _check(requirements,lookup):
    checks=[]
    for req in array(requirements,0,32):
        obj(req,"claim_id subject expected")
        key=identifier(req["claim_id"])
        row=lookup.get(key,dict(status="missing",claim={},citations=[]))
        expected=req.get("expected",{})
        if not isinstance(expected,dict):
            raise ValueError("Expected a claim filter.")
        if row["claim"] and any(row["claim"].get(k)!=v for k,v in expected.items()):
            raise ValueError("Claim does not match the requested test.")
        if row["claim"].get("subject") and row["claim"]["subject"].casefold()!=_text(req,"subject").casefold():
            raise ValueError("Claim subject mismatch.")
        checks.append(dict(claim_id=key,**row))
    statuses={r["status"] for r in checks}
    status=("blocked" if "contradicted" in statuses else "needs_evidence" if statuses-{"supported"} else "eligible")
    return dict(status=status,checks=checks)

def rank(d):
    obj(d,"criteria options report")
    criteria={}
    for c in array(d["criteria"],1,12):
        obj(c,"id weight direction min max")
        key=identifier(c["id"])
        w=number(c["weight"])
        if key in criteria or w<=0 or c["direction"] not in ("min","max"):
            raise ValueError("Invalid criterion.")
        if "min" in c and "max" in c and number(c["min"])>number(c["max"]):
            raise ValueError("Inconsistent bounds.")
        criteria[key]=(w,c)
    lookup=index(d.get("report"))
    seen=set()
    reviews=[]
    checks_budget=0
    feasible={}
    uncertain=[]
    for option in array(d["options"],1,30):
        obj(option,"id subject scores required")
        name=identifier(option["id"])
        if name in seen or set(option["scores"])!=set(criteria):
            raise ValueError("Duplicate option or unequal scoring keys.")
        seen.add(name)
        scores={k:number(v) for k,v in option["scores"].items()}
        findings=[]
        for k,x in scores.items():
            c=criteria[k][1]
            if ("min" in c and x<number(c["min"])) or ("max" in c and x>number(c["max"])):
                findings.append(f"{k} outside required bounds")
        required=[]
        for item in array(option.get("required",[]),0,20):
            req={"claim_id":item} if isinstance(item,str) else dict(obj(item,"claim_id expected"))
            required.append(dict(req,subject=option.get("subject",name)))
        check=_check(required,lookup)
        checks_budget += sum(len(r["citations"]) for r in check["checks"])
        if checks_budget>256:
            raise ValueError("Decision citation budget exceeded.")
        if findings:
            check["status"]="blocked"
        if check["status"]=="eligible":
            feasible[name]=scores
        elif check["status"]=="needs_evidence":
            uncertain.append(name)
        reviews.append(dict(id=name,violations=findings,**check))
    normalized={name:{} for name in feasible}
    weights={key:w for key,(w,_) in criteria.items()}
    if feasible:
        for k,(_,c) in criteria.items():
            vals=[x[k] for x in feasible.values()]
            low,high=min(vals),max(vals)
            for name,x in feasible.items():
                u=F(1) if high==low else (x[k]-low)/(high-low)
                normalized[name][k]=u if high==low or c["direction"]=="max" else 1-u
    def evaluate(w):
        totals={name:sum(w[k]*v for k,v in values.items())/sum(w.values())
                for name,values in normalized.items()}
        winners=sorted(name for name,v in totals.items() if v==max(totals.values()))
        return winners,{name:str(totals[name]) for name in sorted(totals,key=lambda x:-totals[x])}
    def dominates(x,y):
        return all(x[k]>=y[k] for k in x) and any(x[k]>y[k] for k in x)
    pareto=[name for name,x in normalized.items() if not any(dominates(y,x) for y in normalized.values())]
    leaders,scores=evaluate(weights)
    sensitivity=[dict(criterion=k,factor=str(m),leaders=evaluate({**weights,k:w*m})[0])
                 for k,w in weights.items() for m in [F(1,2),F(2)]]
    status=("needs_evidence" if uncertain else "infeasible" if not leaders else "tied" if len(leaders)>1
            else "recommended")
    return dict(status=status,selected=[] if uncertain else leaders,ranking=scores,pareto=pareto,
                pending=uncertain,validation=reviews,criteria=d["criteria"],sensitivity=sensitivity,
                unstable=any(r["leaders"]!=leaders for r in sensitivity),
                rationale={"recommended":"Highest normalized utility among eligible options.",
                           "infeasible":"All options violate a constraint.",
                           "needs_evidence":"At least one viable option lacks decisive evidence.",
                           "tied":"Eligible leaders have equal exact utility."}[status],
                assumptions=["Caller supplies criterion values and authenticates evidence reports."])
