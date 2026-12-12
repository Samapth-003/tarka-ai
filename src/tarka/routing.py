"""Small multinomial Naive Bayes classifier. Selects a tool only for typed arguments."""
import json
from math import log
from collections import Counter
from pathlib import Path
from functools import lru_cache
import re

def words(text):
    return [s for s in re.findall("[a-z]+",text.lower()) if s not in
            {"a","the","is","an","my","this","from","to","between","on","for","in","these","of","under"}]

def fit(rows):
    by_label={k:Counter(w for q in questions for w in words(q)) for k,questions in rows.items()}
    vocab=sorted(set().union(*by_label.values()))
    return {k:{w:log((counts[w]+.35)/(sum(counts.values())+.35*len(vocab))) for w in vocab}
            for k,counts in by_label.items()}

@lru_cache
def model():
    return json.loads(Path(__file__).with_name("router.json").read_text())

def route(text, checkpoint=None):
    state=checkpoint or model()
    tokens=words(text)
    scores=sorted(((sum(row.get(x,0) for x in tokens),label) for label,row in state["weights"].items()),reverse=True)
    margin=scores[0][0]-scores[1][0]
    return {"tool":scores[0][1] if margin>=state["threshold"] else None,
            "margin":round(margin,5),"model":"routing-nb-1"}
