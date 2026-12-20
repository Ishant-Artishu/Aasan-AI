import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api } from '../../services/api'
import { evidence, localNote, type BriefInput, type Language, type Task } from '../../services/briefing'

export function Briefing({eventId}:{eventId:string}) {
  const {data}=useQuery({queryKey:['event',eventId],queryFn:()=>api.getEventDashboard(eventId),enabled:false})
  const ev=evidence(data)
  if (!ev) return <p className="rounded-lg bg-white p-3 text-xs text-charcoal">Run Resilience Tests for the active plan to unlock an Amazon Bedrock briefing.</p>
  return <BriefPanel key={JSON.stringify([eventId,data?.latestCertificate?.certificateId,ev])} value={ev}/>
}

export function BriefPanel({value}:{value:NonNullable<ReturnType<typeof evidence>>}) {
  const [language,setLanguage]=useState<Language>('Hinglish')
  const [task,setTask]=useState<Task>('team')
  const {facts:f,compare}=value
  const draft=useMutation({mutationFn:(request:BriefInput)=>api.draftBrief(request),retry:false})
  const send=()=>draft.mutate({language,task,facts:task==='compare' && compare ? {...f,...compare} : f})
  return <section aria-label="Organizer briefing" className="rounded-xl border border-gold/40 bg-white p-4 text-charcoal shadow-sm">
    <p className="text-[10px] font-bold uppercase tracking-widest text-burgundy">Amazon Bedrock · Nova Lite</p>
    <h3 className="mb-2 mt-1 font-serif text-xl font-semibold text-burgundy">Brief the floor team</h3>
    <div className="rounded-lg bg-ivory p-3 text-xs leading-5">
      <strong>{f.verified}/{f.total} verified</strong> · {f.failed} failed · {f.unresolved} unresolved
      <p>{f.guests} guests · {f.reserve} spare seats · {f.moveLimit} moves allowed</p>
      {f.failed>0 && <p>Failed example · {f.failedCategory.toLowerCase().split('_').join(' ')}</p>}
      {task==='compare' && compare && <p>Comfort-first verified {compare.baselineVerified}/{f.total} with {compare.baselineUnresolved} unresolved. Preference penalty was {compare.baselinePenalty} vs {compare.activePenalty} for the active plan. Lower is better.</p>}
    </div>
    <div className="mt-3 flex flex-wrap gap-2 text-xs">
      <select aria-label="Briefing goal" value={task} disabled={draft.isPending} className="min-w-0 flex-1 rounded-lg border border-gold/40 bg-white p-2"
        onChange={e=>{setTask(e.target.value as Task);draft.reset()}}>
        <option value="team">Team briefing</option><option value="rehearse">Rehearse a disruption</option>
        <option value="compare" disabled={!compare}>Explain the trade-off</option>
      </select>
      <select aria-label="Briefing language" value={language} disabled={draft.isPending} className="rounded-lg border border-gold/40 bg-white p-2"
        onChange={e=>{setLanguage(e.target.value as Language);draft.reset()}}>
        {['English','Hindi','Hinglish'].map(l=><option key={l}>{l}</option>)}
      </select>
    </div>
    {!compare && <p className="mt-2 text-xs">Build a matching comparison in Resilience Lab to unlock the trade-off briefing.</p>}
    <p className="my-3 text-xs leading-5 text-charcoal/80">Sends the summary above and your choices only. Guest names and typed instructions stay out of the model prompt. AWS usage may cost money.</p>
    <button type="button" onClick={send} disabled={draft.isPending} className="w-full rounded-lg bg-burgundy px-4 py-2.5 text-xs font-semibold text-ivory disabled:opacity-50">
      {draft.isPending?'Drafting…':'Generate briefing'}
    </button>
    <div role="status" aria-live="polite" className="text-sm leading-6">
      {draft.isSuccess && <div className="mt-3 border-t border-gold/30 pt-3">
        <b className="text-xs text-burgundy">Amazon Bedrock draft · {draft.data.model}</b>
        <p className="whitespace-pre-line">{draft.data.text}</p><p className="mt-2 text-xs">Check this draft against your certificate. No seating changes were made.</p>
      </div>}
      {draft.isError && <div className="mt-3 rounded-lg bg-ivory p-3"><b>Local checklist</b>
        <p>{localNote(language,f)}</p><p className="mt-1 text-xs">No Bedrock draft. {draft.error.message}</p></div>}
    </div>
  </section>
}
