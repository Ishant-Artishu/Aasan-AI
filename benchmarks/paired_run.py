"""Matched, held-out evaluation of AASAN's existing solver. No cloud or credentials."""
from __future__ import annotations
import argparse, hashlib, json, os, platform, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
import ortools, pydantic
from datasets.generator import generate_guests, generate_venue
from backend.src.domain import Guest, VenueConfig, ResilienceContract, DisruptionScenario
from backend.src.optimization import solve_with_strategy, DEFAULT_RAPID_STRATEGIES
from backend.src.resilience import generate_scenarios_from_contract, evaluate_single_scenario, score_candidate_results

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def inputs(seed,n=400):
    raw=generate_guests(total_guests=n,num_families=round(n*.13),warm_pref_count=round(n/8),
        wheelchair_count=round(n/50),caregiver_pairs=round(n/50),separation_pairs=round(n*.0375),seed=seed)
    g=[Guest.model_validate(x) for x in raw]
    v=VenueConfig.model_validate(generate_venue(num_tables=(n*105+999)//1000,
        accessible_tables=round(n/40),seed=seed))
    return g,v

def solve(args):
    seed, strategy, sec, n=args
    g,v=inputs(seed,n)
    return solve_with_strategy(f"run-{seed}",g,v,[],strategy,sec,2,1,1)

def evaluate(args):
    seed,n,plan,scenario,k,sec=args
    g,v=inputs(seed,n)
    return evaluate_single_scenario(plan,scenario,g,v,[],k,sec,1)

def design(seed,n,k,all_zones=False):
    g,v=inputs(seed,n)
    assert len(g)==n and len({x.guestId for x in g})==n
    train=generate_scenarios_from_contract(ResilienceContract(eventId=f"run-{seed}",
        maxUnexpectedFamilySize=6,additionalWheelchairPositions=2,heatedZoneFailuresTolerated=3 if all_zones else 1,
        tableFailuresTolerated=1,maxExistingGuestRelocation=k,combinedDisruptionsEnabled=True),v,g)
    test=[DisruptionScenario.model_validate(x) for x in json.loads((ROOT/"datasets/unseen_test_scenarios.json").read_text()) if x["scenarioId"]!="U07"]
    if all_zones:
        # Avoid a repeated H3-only trial. Add a new combination with two guests and H2.
        test[3] = DisruptionScenario.model_validate(dict(scenarioId="U04b",type="COMBINED",
            name="Family of 2 and H2 outage",subScenarios=[
             dict(scenarioId="U04b-1",type="UNEXPECTED_FAMILY",name="Family of 2",params={"guestCount":2}),
             dict(scenarioId="U04b-2",type="HEATER_FAILURE",name="H2 offline",params={"zoneId":"H2"})]))
    # Two fixed cross-family pairs, independent of assignment, one per split.
    heads=list({x.familyId:x for x in g}.values())
    pairs=[(a.guestId,b.guestId) for i,a in enumerate(heads) for b in heads[i+1:] if b.guestId not in a.mustNotSitWith]
    for batch,pair in [(train,pairs[0]),(test,pairs[-1])]:
        for s in batch:
            if s.type.value=="NEW_SEPARATION": s.params={"guestIds":list(pair)}
    return train,test

def eligible(p):
    return p.validationStatus.value=="PASSED" and p.solverStatus.value in ("OPTIMAL","FEASIBLE")

def trim(row):
    return row.model_dump(mode="json",exclude={"newAssignments","relocations","candidateId"})

def run(cfg):
    dest=Path(cfg.out)
    dest.mkdir(parents=True,exist_ok=True)
    n,k=cfg.size,cfg.k
    seeds=cfg.seeds
    strategies=DEFAULT_RAPID_STRATEGIES
    jobs=[(s,t,cfg.plan,n) for s in seeds for t in strategies]
    out={"config":vars(cfg),"python":platform.python_version(),"ortools":ortools.__version__,
        "pydantic":pydantic.__version__,"weddings":[]}
    start=time.monotonic()
    with ProcessPoolExecutor(max_workers=min(4,cfg.workers)) as pool:
        pending=[pool.submit(solve,job) for job in jobs]
        plans={s:{} for s in seeds}
        for job,f in zip(jobs,pending):
            s,t,_,_=job
            p=f.result()
            label=t.value[0]
            plans[s][label]=p
            print(s,label,p.solverStatus.value,p.validationStatus.value,p.preferenceCost,p.runtimeMs,flush=True)
    with ProcessPoolExecutor(max_workers=cfg.workers) as pool:
        for seed in seeds:
            train,test=design(seed,n,k,cfg.all_zones)
            g,v=inputs(seed,n)
            candidates=plans[seed]
            ok={t:p for t,p in candidates.items() if eligible(p)}
            entry={"seed":seed,"guests":n,"capacity":sum(t.capacity for t in v.tables),
              "guestsHash":fingerprint([x.model_dump(mode='json') for x in g]),"venueHash":fingerprint(v.model_dump(mode='json')),
              "selection":[s.model_dump(mode="json") for s in train],"holdout":[s.model_dump(mode="json") for s in test],
              "candidates":{t:dict(name=p.strategyName,solver=p.solverStatus.value,validator=p.validationStatus.value,
                    ms=p.runtimeMs,cost=p.preferenceCost if eligible(p) else None,assignments=p.assignments) for t,p in candidates.items()}}
            out["weddings"].append(entry)
            if "A" not in ok:
                entry["excluded"]="Baseline unresolved or invalid"
                continue
            def batch(labels,scenarios):
                tasks=[(seed,n,ok[t],sc,k,cfg.recovery) for sc in scenarios for t in labels]
                ans={t:[] for t in labels}
                for j,row in enumerate(pool.map(evaluate,tasks)):
                    t=labels[j%len(labels)]
                    assert row.candidateId==ok[t].planId and row.scenarioId==tasks[j][3].scenarioId
                    ans[t].append(row)
                return ans
            print("Selection",seed,len(ok)*len(train),flush=True)
            rows=batch(list(ok),train)
            def rank(t):
                x=score_candidate_results(rows[t])
                return (-x.verifiedCount,x.worstCaseRelocation,x.meanRelocation,ok[t].preferenceCost,ok[t].runtimeMs)
            for t in ok:
                entry["candidates"][t]["train"]=[trim(r) for r in rows[t]]
                entry["candidates"][t]["rank"]=rank(t)
            winner=min(ok,key=rank)
            entry['selected']=winner
            print(seed,"winner",winner,rank(winner),"baseline",rank("A"),flush=True)
            # Freeze selection before scoring unseen cases. A vs A shares the same observations.
            held=batch(list(dict.fromkeys(["A",winner])),test)
            for t,rs in held.items():
                entry["candidates"][t]["test"]=[trim(r) for r in rs]
                print(seed,"held out",t,score_candidate_results(rs),flush=True)
            (dest/"partial.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
    out['wallSeconds']=round(time.monotonic()-start,2)
    (dest/"results.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
    (dest/"partial.json").unlink(missing_ok=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--seeds",type=int,nargs="+",default=[2026,2027,2028])
    p.add_argument("--size",type=int,choices=[400],default=400)
    p.add_argument("--plan",type=float,default=15)
    p.add_argument("--recovery",type=float,default=4)
    p.add_argument("--k",type=int,default=5)
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--out",default="benchmarks/replay")
    p.add_argument("--all-zones",action="store_true")
    cfg=p.parse_args()
    if cfg.workers<1 or cfg.recovery<=0 or cfg.plan<=0 or len(set(cfg.seeds))!=len(cfg.seeds):
        p.error("Choose positive limits, at least one worker and distinct seeds.")
    if (Path(cfg.out)/"results.json").exists():
        p.error("Choose a new --out folder to preserve existing measurements.")
    run(cfg)
