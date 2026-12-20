import { useState } from 'react'
import { Download, RotateCcw } from 'lucide-react'
import type { ComparisonResult } from '../types/aasaan'
import { countAt, eligibleMoves, pairedMoves, publicSnapshot } from '../services/coverage'

export function BudgetAdvisor({comp,saved,guests}: {comp:ComparisonResult; saved:number; guests:number}) {
  const [k,setK] = useState(saved)
  const rows = comp.aasanResults
  if (!rows.length) return null
  const base = comp.conventionalResults
  const numbers = [...rows,...base].map(eligibleMoves).filter((x):x is number=>x!==null)
  const max = Math.min(100,Math.max(12,saved,...numbers))
  const steps = [...new Set([0,...numbers.filter(n=>n<=max),saved])].sort((a,b)=>a-b)
  const now = countAt(rows,k)
  const next = steps.find(n=>n>k && countAt(rows,n)>now)
  const minimum = steps.find(n=>countAt(rows,n)===rows.length)
  const shared = pairedMoves(comp)
  const download = () => {
    const blob = new Blob([JSON.stringify(publicSnapshot(comp,saved,guests),null,2)],{type:'application/json'})
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = 'AASAN-comparison-K'+saved+'-'+Date.now()+'.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  }
  return <section className="rounded-xl border border-gold/40 bg-ivory/60 p-5" aria-label="Relocation budget advisor">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><p className="text-[10px] font-bold uppercase tracking-widest text-gold-dark">Budget advisor · preview only</p>
      <h4 className="mt-1 font-serif text-xl font-semibold text-burgundy">How many guests can you move?</h4></div>
      <button type="button" onClick={download} className="inline-flex items-center gap-2 rounded-lg border border-burgundy/30 bg-white px-3 py-2 text-xs font-semibold text-burgundy">
        <Download size={15}/> Export saved comparison</button>
    </div>
    <div className="my-4 grid gap-5 md:grid-cols-2">
      <div>
        <label htmlFor="preview-k" className="flex items-baseline justify-between text-xs">
          Maximum moves per disruption <b className="text-lg text-burgundy">{k}</b></label>
        <input type="range" min={0} max={max} id="preview-k" value={k} onChange={e=>setK(Number(e.target.value))}
          className="w-full cursor-pointer accent-burgundy" />
        <div className="flex items-center justify-between text-xs text-charcoal/75"><span>0</span>
          <button onClick={()=>setK(saved)} type="button" className="inline-flex items-center gap-1 text-burgundy underline"><RotateCcw size={12}/> Saved limit {saved}</button>
          <span>{max}</span></div>
      </div>
      <div aria-live="polite" className="space-y-3">
        {[{name:'Comfort-first',list:base,color:'bg-charcoal/50'},{name:'AASAN RAPID',list:rows,color:'bg-burgundy'}].map(({name,list,color})=>
          <div key={name} className="text-xs">
            <div className="flex justify-between"><span>{name}</span><b>{countAt(list,k)} / {list.length}</b></div>
            <div className="mt-1 h-2 overflow-hidden rounded bg-black/5"><div className={'h-full rounded '+color} style={{width:100*countAt(list,k)/Math.max(list.length,1)+'%'}}/></div>
          </div>)}
      </div>
    </div>
    <p className="text-sm font-semibold text-burgundy" role="status">
      {next != null ? 'At '+next+' moves, RAPID would cover '+countAt(rows,next)+' of '+rows.length+' recorded cases. ' : ''}
      {minimum != null ? 'All recorded RAPID recoveries fit at '+minimum+' moves or more.' :
        'Some cases cannot be covered by raising this limit alone using the available results.'}
    </p>
    <p className="mt-2 text-xs leading-5 text-charcoal/75">This preview uses the recorded recoveries. It never changes the contract, runs a solver or issues a certificate. Failed validation and unresolved cases stay excluded.</p>
    {shared.count>0 && <p className="mt-2 border-t border-gold/25 pt-2 text-xs leading-5">
      At the saved limit, both plans verified <b>{shared.count}</b> of the same scenarios. Across those cases, comfort-first recorded <b>{shared.before}</b> moves and RAPID recorded <b>{shared.after}</b>.
    </p>}
  </section>
}
