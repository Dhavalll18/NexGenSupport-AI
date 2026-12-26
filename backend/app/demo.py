"""Public, isolated fictional corpus. No database, API key, uploads or history."""
import re

POLICIES = (
    ("Returns and exchanges", "Unopened items may be returned within 30 days of purchase with proof of purchase. Exchange requests follow the same 30-day window.", ("return", "refund", "exchange", "unopened", "purchase")),
    ("Warranty", "The standard product warranty lasts 12 months from the date of purchase. Accidental damage is not covered.", ("warranty", "guarantee", "coverage", "accidental")),
    ("Support hours", "Support is available Monday to Friday, 9 AM to 6 PM IST. The support desk is closed on weekends.", ("support", "hours", "weekend", "available", "contact", "open", "time")),
    ("Damaged deliveries", "Customers should report damaged deliveries within 7 days of receipt and include photographs of the packaging.", ("damaged", "damage", "delivery", "deliveries", "packaging", "broken", "report")),
    ("Order tracking", "A tracking link is sent by email after dispatch. Orders typically dispatch within two business days.", ("track", "tracking", "dispatch", "shipment", "shipping", "order")),
)
# Common question fillers should not accidentally select a policy.
FILLERS = {"what","which","when","where","how","many","much","long","days","months","can","could","would","should","policy","policies","information","tell","give","details","please","help","company","customer","customers"}

def normalize(value):
    return re.sub(r"[^a-z0-9 ]", " ", value.lower()).split()

def demo_answer(question):
    words = set(normalize(question)) - FILLERS
    if words & {"summarize","summary","overview"}:
        selected = list(POLICIES)
    else:
        matches = []
        for i, (name, content, aliases) in enumerate(POLICIES):
            keys = set(aliases)
            score = sum(1 for word in words if word in keys or (word.endswith("s") and word[:-1] in keys) or (word+"s" in keys))
            if score:
                matches.append((score, i))
        selected = [POLICIES[i] for _,i in sorted(matches,key=lambda x:(-x[0],x[1]))[:3]]
    citations = [{"source":"Fictional demo policy — "+name,"chunk":i+1,"snippet":content} for i,(name,content,_) in enumerate(selected)]
    return {
        "data":"\n\n".join(f"{c['snippet']} [{i+1}]" for i,c in enumerate(citations)) if citations else "I couldn't find an answer in the fictional demo policies. Try returns, warranty, support hours, damaged deliveries or tracking.",
        "citations":citations, "mode":"extractive" if citations else "no_match", "retrieval":"demo-keyword"
    }
