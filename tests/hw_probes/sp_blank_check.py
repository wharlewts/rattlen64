"""Separate guest observable changes from privileged timing diagnostics."""
from collections import Counter
import json

from sp_blank import PIN,RUNNERS,require
from sp_blank_plan import PLAN,RESULT,OBSERVATIONS,signature,forecast,old
from sp_polarity_plan import bit,phase,schedule


def guest(raw,limits):
    """Single guest reference. Requires no model label, clock origin or host trace."""
    require(len(raw)==7 and all(type(v) is int and 0<=v<2**32 for v in raw) and
            max(raw[1::2])<2**24,"clock reference")
    counts,dp = signature(raw)
    return (counts,dp),counts[0]>limits[0] and dp[0]>limits[1],phase(raw)


def validate(target,original,pair):
    a,b = pair
    require(a["host"]["entry"]==b["host"]["entry"] and
            a["host"]["markers"][0][:4]==b["host"]["markers"][0][:4],"different window entry")
    for blank,trial in enumerate(pair):
        host,sample = trial["host"],trial["sample"]
        start,stop = host["markers"]
        ctrl = 0x320c if blank else 0x320e
        require(start[1]==0x80000d00 and stop[1]==0x80000d54 and stop[0]-start[0]==21 and
                stop[2]-start[2]==sum(host["durations"][:21]) and len(host["durations"])==22
                and start[3:]==[0x320e,ctrl] and stop[3:]==[ctrl,0x320e],"mode window")
        require(sample["key"]==original["key"] and len(sample["issue"])==120 and
                set(sample["issue"])<=set("036"),"identity")
        bits = "".join(str(bit(int(q),g,op)) for q,(g,op) in
                       zip(sample["issue"],schedule(*sample["key"][3:5]),strict=True))
        require(bits==sample["bits"],"queue prediction")


def score(report):
    plan = old.read(PLAN,PIN)
    require(plan==forecast() and report["plan"]==PIN and report["runners"]==RUNNERS,"scope")
    panel = old.read(RESULT)
    counts = [Counter(),Counter()]
    for target,group in zip(plan["targets"],report["pairs"],strict=True):
        original = panel["results"][target["label"]][target["index"]]
        for ordinal,pair,c in zip((23,24),group,counts,strict=True):
            validate(target,original,pair)
            a,b = [trial["sample"] for trial in pair]
            if ordinal==23:
                require(a==original,"observer changed prior result")
                h = pair[1]["host"]
                c["host_forecast_errors"] += h["durations"]!=target["durations"] or h["slots"]!=target["slots"]
                c["issue_forecast_errors"] += b["issue"]!=target["issue"]
                c["bit_forecast_errors"] += b["bits"]!=target["bits"]
            if not original["key"][-1]:
                clocks = group
                x,alert,p = guest(a["reference"],plan["bounds"])
                y,blank_alert,q = guest(b["reference"],plan["bounds"])
                if ordinal==23:
                    c["guest_forecast_errors"] += list(y)!=target["blank"]
                c["pairs"] += 1
                c["active_unclassified"] += p is None
                c["blank_unclassified"] += q is None
                c["wrong_origin"] += p not in (None,6) or q not in (None,6)
                c["signature_changes"] += x!=y
                c["alerts"] += alert
                c["false_alarm"] += alert and x==y
                c["miss"] += not alert and x!=y
                c["blank_alerts"] += blank_alert
                if x!=y and not alert:
                    left,right = a["reference"],b["reference"]
                    c["first_count_only"] += left[0]==right[0]+1 and left[1:]==right[1:]
                differences = [u-v for u,v in zip(pair[0]["host"]["durations"],
                                                    pair[1]["host"]["durations"],strict=True)]
                c["host_plus_18"] += sum(differences)==18
                c["host_cancel"] += [(i,t) for i,t in enumerate(differences) if t]==[(7,1),(10,-1)]
                c["issue_changes"] += a["issue"]!=b["issue"]
                c["bit_changes"] += a["bits"]!=b["bits"]
            else:
                for status,clock in zip(pair,clocks[ordinal-23],strict=True):
                    s,t = status["sample"],clock["sample"]
                    r = s["reference"]
                    require(len(set(r[1::2]))==1 and r[1]&~8==128 and t["reference"][::2]==r[::2]
                            and all(s[k]==t[k] for k in ("issue","bits","trace")),"observer pair")
    return counts


if __name__=="__main__":
    print(json.dumps(score(old.read(OBSERVATIONS)),indent=2))
