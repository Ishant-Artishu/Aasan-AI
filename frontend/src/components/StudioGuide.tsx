import { useId, useRef, useState } from 'react'
import { CircleHelp, X } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'

const stops = [
  ['', 'Start with the room', 'Check the guest count and spare seats. Select a table to inspect who sits there. If you already have a plan, keep it for the comparison.'],
  ['guests', 'Protect guest needs', 'Check caregivers, wheelchair requirements and groups that must sit together. Changing these inputs can invalidate a saved plan.'],
  ['venue', 'Read the floor plan', 'Locate the heated zones, accessible tables and draughts. An empty seat only helps if the guest can use it.'],
  ['resilience', 'See what the plan survives', 'Open a failed scenario to see why it exceeded the move limit. The comparison includes a budget preview. Moving that slider leaves your saved plan untouched.'],
  ['live', 'Rehearse an arrival', 'Preview a disruption to see proposed changes. Keep the original plan by leaving the changes uncommitted.'],
  ['certificate', 'Keep a copy', 'Export the current certificate before changing the contract. The certificate covers the specific scenarios that were tested.']
]
export function StudioGuide({eventId,disabled}:{eventId:string; disabled:boolean}) {
  const [open,setOpen]=useState(false)
  const loc=useLocation(), go=useNavigate(), label=useId()
  const trigger=useRef<HTMLButtonElement>(null)
  const root='/events/'+encodeURIComponent(eventId)
  const index=Math.max(0,stops.findIndex(([path])=>loc.pathname===root+(path?'/'+path:'')))
  const close=()=>{setOpen(false);trigger.current?.focus()}
  const visit=(i:number)=>{
    if (i===stops.length) {close();return}
    if (disabled) return
    go(root+(i?'/'+stops[i][0]:''))
    window.scrollTo(0,0)
  }
  return <>
    <button ref={trigger} type="button" aria-expanded={open} onClick={()=>setOpen(!open)} className="inline-flex items-center gap-1 rounded-lg border border-ivory/30 px-2 py-2 text-xs text-ivory">
      <CircleHelp size={15}/><span className="hidden sm:inline">Guide</span><span className="sr-only sm:hidden">Guide</span>
    </button>
    {open && <aside aria-labelledby={label} onKeyDown={e=>{if(e.key==='Escape')close()}}
      className="fixed bottom-5 right-5 z-40 w-[min(22rem,90vw)] rounded-2xl border border-gold/50 bg-white p-5 text-charcoal shadow-xl">
      <div className="flex items-center justify-between text-xs font-semibold text-burgundy">
        <span>Venue tour · {index+1} of {stops.length}</span>
        <button type="button" autoFocus onClick={close} aria-label="Close guide"><X size={17}/></button>
      </div>
      <div className="my-3 flex gap-1">{stops.map(([,title],i)=><span key={title} className={'h-1 flex-1 rounded '+(i<=index?'bg-burgundy':'bg-gold/20')}/>)}</div>
      <div aria-live="polite"><h3 id={label} className="font-serif text-lg font-semibold text-burgundy">{stops[index][1]}</h3>
        <p className="mt-2 text-sm leading-5">{stops[index][2]}</p></div>
      <div className="mt-4 flex justify-between text-xs font-semibold">
        <button type="button" onClick={()=>visit(index-1)} disabled={disabled||!index} className="px-3 py-2 disabled:opacity-30">Back</button>
        <button type="button" className="rounded-lg bg-burgundy px-4 py-2 text-white disabled:opacity-50" disabled={disabled} onClick={()=>visit(index+1)}>{index===stops.length-1?'Finish':'Next'}</button>
      </div>
    </aside>}
  </>
}
