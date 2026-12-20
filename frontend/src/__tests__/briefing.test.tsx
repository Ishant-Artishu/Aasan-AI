import {afterEach,expect,it,vi} from 'vitest'
import {render,screen,cleanup,fireEvent} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {api} from '../services/api'
import {AiCoordinatorDrawer} from '../components/ai/AiCoordinatorDrawer'
import {evidence} from '../services/briefing'
import type {EventDashboardData} from '../types/aasaan'
const row={scenarioId:'secret',scenarioType:'TABLE_UNAVAILABLE',verificationStatus:'FAILED',movedGuests:10,scenarioName:'private name'}
const d={event:{eventId:'event-secret',activePlanId:'D',inputVersion:1,conventionalPlanId:'A'},
  contract:{maxExistingGuestRelocation:5},
  activePlan:{planId:'D',inputVersion:1,validationStatus:'PASSED',assignments:{'private':'T01'}},
  latestCertificate:{eventId:'event-secret',planId:'D',inputVersion:1,confirmedGuests:400,strategicReserveCapacity:20,
    contractSummary:{maxExistingGuestRelocation:5},verifiedScenarios:0,failedScenarios:1,
    totalScenarios:1,unverifiedScenarios:0,scenarioResults:[row]},
  comparison:{eventId:'event-secret',aasanResults:[row],
    aasan:{planId:'D',totalScenarios:1,verifiedScenarios:0,failedScenarios:1,unverifiedScenarios:0,initialPreferenceCost:7606},
    conventional:{planId:'A',totalScenarios:1,verifiedScenarios:0,unverifiedScenarios:0,initialPreferenceCost:2972}}
} as unknown as EventDashboardData
afterEach(()=>{cleanup();vi.restoreAllMocks()})
function mount(){
 const qc=new QueryClient()
 qc.setQueryData(['event','event-secret'],d)
 render(<QueryClientProvider client={qc}><AiCoordinatorDrawer eventId="event-secret" open onClose={()=>{}}/></QueryClientProvider>)
}
it('rejects outdated certificates and stale comparisons',()=>{
 expect(evidence({...d,latestCertificate:{...d.latestCertificate!,outdated:true}})).toBeNull()
 expect(evidence({...d,contract:{...d.contract,maxExistingGuestRelocation:12}})).toBeNull()
 expect(evidence({...d,event:{...d.event,conventionalPlanId:'other'}})?.compare).toBeNull()
})
it('only sends summary data on click and clears the prior draft after a change',async()=>{
 const call=vi.spyOn(api,'draftBrief').mockResolvedValue({provider:'Amazon Bedrock',model:'amazon.nova-lite-v1:0',text:'Check the room.'})
 mount()
 expect(call).not.toHaveBeenCalled()
 fireEvent.change(screen.getByLabelText('Briefing goal'),{target:{value:'compare'}})
 fireEvent.click(screen.getByText('Generate briefing'))
 await screen.findByText('Check the room.')
 const data=call.mock.calls[0][0]
 expect(data.facts.baselinePenalty).toBe(2972)
 expect(JSON.stringify(data)).not.toMatch(/secret|Sharma|private|T01|Gupta|instruction/)
 fireEvent.change(screen.getByLabelText('Briefing language'),{target:{value:'Hindi'}})
 expect(screen.queryByText('Check the room.')).toBeNull()
})
it('switches to a labelled local checklist when model access fails',async()=>{
 const call=vi.spyOn(api,'draftBrief').mockRejectedValue(new Error('Model access denied.'))
 mount()
 fireEvent.click(screen.getByText('Generate briefing'))
 await screen.findByText('Local checklist')
 expect(call).toHaveBeenCalledTimes(1)
 expect(screen.getByText('Interpret Instruction')).toBeEnabled()
})
