import type { EventDashboardData } from '../types/aasaan'

export type Language = 'English' | 'Hindi' | 'Hinglish'
export type Task = 'team' | 'rehearse' | 'compare'
export type Facts = {
  guests:number; reserve:number; moveLimit:number; verified:number; total:number
  failed:number; unresolved:number; failedCategory:string
}
type Comparison = { baselineVerified:number; baselineUnresolved:number; activePenalty:number; baselinePenalty:number }
export type BriefInput = {language:Language; task:Task; facts:Facts & Partial<Comparison>}
export type Draft = {provider:string; model:string; text:string}

export function evidence(d: EventDashboardData | undefined) {
  const p=d?.activePlan, c=d?.latestCertificate
  if (!d || !c || !p || c.outdated || c.status==='OUTDATED' || c.planId!==p.planId ||
    c.eventId!==d.event.eventId || d.event.activePlanId!==p.planId ||
    p.validationStatus!=='PASSED' || c.inputVersion!==d.event.inputVersion ||
    p.inputVersion!==d.event.inputVersion || !c.totalScenarios ||
    c.contractSummary.maxExistingGuestRelocation!==d.contract.maxExistingGuestRelocation) return null
  const failure = c.scenarioResults.find(r=>r.verificationStatus==='FAILED')
  const facts:Facts={guests:c.confirmedGuests,reserve:c.strategicReserveCapacity,
    moveLimit:d.contract.maxExistingGuestRelocation,verified:c.verifiedScenarios,
    failed:c.failedScenarios,unresolved:c.unverifiedScenarios,total:c.totalScenarios,
    failedCategory:failure?.scenarioType ?? 'NONE'}
  const comp=d.comparison
  const compare=comp && comp.eventId===d.event.eventId && comp.aasan.planId===p.planId &&
    comp.conventional.planId===d.event.conventionalPlanId &&
    comp.aasan.totalScenarios===facts.total && comp.conventional.totalScenarios===facts.total &&
    comp.aasan.verifiedScenarios===facts.verified && comp.aasan.failedScenarios===facts.failed &&
    comp.aasan.unverifiedScenarios===facts.unresolved &&
    comp.aasanResults.length===c.scenarioResults.length &&
    comp.aasanResults.every(x=>c.scenarioResults.some(y=>x.scenarioId===y.scenarioId &&
       x.verificationStatus===y.verificationStatus && x.movedGuests===y.movedGuests))
    ? {baselineVerified:comp.conventional.verifiedScenarios,baselineUnresolved:comp.conventional.unverifiedScenarios,
       activePenalty:comp.aasan.initialPreferenceCost,baselinePenalty:comp.conventional.initialPreferenceCost}
    : null
  return {facts,compare}
}

export function localNote(language:Language,f:Facts) {
  if (f.failed) return {
    English:'Rehearse a failed case before opening. Ask the floor lead to check accessible seats and confirm the move limit.',
    Hindi:'मेहमानों के आने से पहले असफल स्थिति का अभ्यास करें। टीम प्रमुख से सुगम सीटों और स्थान बदलने की सीमा की जाँच करवाएँ।',
    Hinglish:'Guests ke aane se pehle failed case ki rehearsal karein. Floor lead se accessible seats aur move limit check karvaein.'
  }[language]
  if (f.unresolved) return {English:'Run the unresolved tests again before relying on this plan.',
    Hindi:'इस योजना पर भरोसा करने से पहले अधूरी जाँच दोबारा चलाएँ।',
    Hinglish:'Plan par bharosa karne se pehle pending tests dobara chalayein.'}[language]
  return {English:'All recorded cases passed. Rehearse a late arrival with the floor lead and keep accessible routes clear.',
    Hindi:'सभी दर्ज जाँच सफल रहीं। देर से आने वाले अतिथि के लिए अभ्यास करें और रास्ते खुले रखें।',
    Hinglish:'Saare recorded tests pass hue. Floor lead ke saath late arrival ki rehearsal karein aur raaste khule rakhein.'}[language]
}
