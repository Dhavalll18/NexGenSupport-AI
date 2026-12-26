"""Reproducible synthetic retrieval benchmark; not a production/LLM accuracy metric."""
import tempfile
import json
from pathlib import Path
from statistics import mean
from app.knowledge import KnowledgeStore
from app.demo import POLICIES

CASES = [
    ("What is the warranty period?","Warranty"),
    ("Are accidental damages covered?","Warranty"),
    ("Can I return unopened items?","Returns and exchanges"),
    ("When can I request an exchange?","Returns and exchanges"),
    ("Is support open on weekends?","Support hours"),
    ("What hours is support available?","Support hours"),
    ("How should damaged deliveries be reported?","Damaged deliveries"),
    ("Where can I find the tracking link?","Order tracking"),
    ("What is the weather in Tokyo?",None),
    ("Does the company sell insurance?",None),
]

def evaluate():
    with tempfile.TemporaryDirectory() as temp:
        store=KnowledgeStore(sqlite_path=str(Path(temp)/"eval.db"))
        # Force disposable SQLite even if a DATABASE_URL is set.
        store.url=None; store.postgres=False
        store.initialize()
        for title, content, _ in POLICIES:
            store.add(title,len(content.encode()),[content])
        rows=[];hits=[];rr=[];negative=[]
        for query,expected in CASES:
            results,mode=store.retrieve(query,limit=3)
            names=[r["name"] for r in results]
            if expected:
                rank=names.index(expected)+1 if expected in names else None
                hits.append(int(rank is not None));rr.append(1/rank if rank else 0)
            else:
                negative.append(int(not names));rank=None
            rows.append({"question":query,"expected":expected,"retrieved":names,"rank":rank,"mode":mode})
    return {"dataset":"10 fictional questions","positive_cases":len(hits),"negative_cases":len(negative),
            "recall_at_3":round(mean(hits),4),"mrr_at_3":round(mean(rr),4),"no_match_accuracy":round(mean(negative),4),"cases":rows}

if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
