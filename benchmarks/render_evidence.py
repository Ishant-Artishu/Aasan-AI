"""Build a portable, dependency-free results explorer and tidy CSV."""
from pathlib import Path
import json,csv,sys

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def secure(row,k):
    n=row['movedGuests']
    if row['solverStatus'] not in ('OPTIMAL','FEASIBLE') or n is None or n<0:
        return None
    if row['verificationStatus']=='VERIFIED':
        assert n is not None and n<=k and not row['hardConstraintViolations'] and not row['lockedGuestsMoved']
        return n
    if row['verificationStatus']=='FAILED' and not row['withinBudget'] and (row.get('failureReason') or '').startswith(f'Required {n} guest relocations, exceeding contract budget K=') and not row['hardConstraintViolations'] and not row['lockedGuestsMoved']:
        assert n>k
        return n
    return None

def pack(file,desc,records):
    data=read(file)
    k=data["config"]["k"]
    assert k==5
    runs=[]
    for w in data["weddings"]:
        if "excluded" in w:
            raise ValueError("Inspect unresolved baselines before publishing results.")
        a=w['candidates']['A']
        choice=w['selected']
        b=w['candidates'][choice]
        assert a["validator"]==b["validator"]=="PASSED"
        assert len(a["assignments"])==len(b["assignments"])==w["guests"]
        assert len(set(s["scenarioId"] for s in w['selection']+w['holdout']))==len(w['selection'])+len(w['holdout'])
        item=dict(seed=w['seed'],choice=choice,ac=a['cost'],bc=b['cost'])
        for part,ids in [('train','selection'),('test','holdout')]:
            rows=[]
            assert len(a[part])==len(b[part])==len(w[ids])
            for x,y,s in zip(a[part],b[part],w[ids]):
                assert x['scenarioId']==y['scenarioId']==s['scenarioId']
                for obs in [x,y]:
                    assert obs['verificationStatus'] in ('VERIFIED','FAILED','UNVERIFIED')
                m,n=secure(x,k),secure(y,k)
                rows.append([s['name'].replace("Unseen: ","").replace("Unseen Combined: ",""),m,n])
                records.append([desc,w['seed'],part,choice,s['scenarioId'],s['name'],x['movedGuests'],y['movedGuests'],x['verificationStatus'],y['verificationStatus'],x['solverStatus'],y['solverStatus'],x['executionTimeMs'],y['executionTimeMs']])
            item[part]=rows
        runs.append(item)
    return runs

def main():
    folder=Path(__file__).resolve().parent
    d=folder/'evidence'
    records=[]
    demo=read(d/'sharma.json')
    output={'demo':demo['observations'],'one':pack(d/'results.json','H1',records),
            'three':pack(d/'zones/results.json','all zones',records)}
    for name in ['one','three']:
        for split in ['train','test']:
            subset=[r for w in output[name] for r in w[split]]
            print(name,split,len(subset),[sum(r[i]!=None and r[i]<=5 for r in subset) for i in (1,2)])
    with (d/'paired_cases.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow('design seed split selected scenario_id description baseline_moves rapid_moves baseline_status rapid_status baseline_solver rapid_solver baseline_ms rapid_ms'.split())
        writer.writerows(records)
    html=(folder/'explorer.template.html').read_text(encoding="utf8")
    (folder/'AASAN_evidence.html').write_text(html.replace('__RUNS__',json.dumps(output,ensure_ascii=True).replace('<',r'\u003c')),encoding="utf8")
if __name__=="__main__":main()
