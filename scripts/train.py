"""Build the local routing checkpoint and choose the rejection margin on development data."""
import sys
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from tarka.routing import fit,route
def dataset(split):
    return json.loads((ROOT/"datasets"/f"routing_{split}.json").read_text())
if __name__=="__main__":
    weights=fit(dataset("train"))
    dev=dataset("dev")
    def score(t):
        return sum(route(x,dict(threshold=t,weights=weights))["tool"]==y for x,y in dev)
    threshold=max([.25,.5,.75,1.,1.25,1.5],key=lambda t:(score(t),t))
    (ROOT/"src/tarka/router.json").write_text(json.dumps(dict(weights=weights,threshold=threshold),sort_keys=True)+"\n")
    print(json.dumps(dict(threshold=threshold,correct=score(threshold),n=len(dev))))
