import {cleanup,render,screen,fireEvent} from '@testing-library/react'
import {afterEach,expect,it} from 'vitest'
import {countAt,eligibleMoves,pairedMoves,publicSnapshot} from '../services/coverage'
import {BudgetAdvisor} from '../components/BudgetAdvisor'
import type {ScenarioResult,ComparisonResult} from '../types/aasaan'

const rows = (values:number[]) => values.map((m,i)=>({
  candidateId:'p',newGuestsAccommodated:0,executionTimeMs:7,relocations:[],scenarioId:'s'+i,scenarioType:'UNEXPECTED_FAMILY',scenarioName:'private name',
  verificationStatus:m<=5?'VERIFIED':'FAILED',withinBudget:m<=5,
  failureReason:m>5?'Required '+m+' guest relocations, exceeding contract budget K=5.':null,
  movedGuests:m,hardConstraintViolations:0,lockedGuestsMoved:0,solverStatus:'FEASIBLE',
  newAssignments:{'private guest':'T01'}
} as ScenarioResult))
const comp = {aasanResults:rows([0,1,3,0,1,3,10,0,1,2,12]),conventionalResults:rows([0,0,3,2,4,7,10,0,1,7,12]),
  aasan:{verifiedScenarios:9},conventional:{verifiedScenarios:7}} as ComparisonResult
afterEach(cleanup)
it('reconstructs the displayed comparison and the actual shared subset',()=>{
  expect([0,1,2,3,5,10,12].map(k=>countAt(comp.aasanResults,k))).toEqual([3,6,7,9,9,10,11])
  expect(pairedMoves(comp)).toEqual({count:7,before:10,after:6})
})
it('leaves failed and unresolved cases out even at the largest limit',()=>{
  const row=rows([8])[0]
  expect(eligibleMoves({...row,lockedGuestsMoved:1})).toBeNull()
  expect(eligibleMoves({...row,verificationStatus:'UNVERIFIED'})).toBeNull()
  expect(eligibleMoves({...row,hardConstraintViolations:1})).toBeNull()
  expect(eligibleMoves({...row,failureReason:'Validation failed'})).toBeNull()
  expect(eligibleMoves({...row,movedGuests:null})).toBeNull()
})
it('does not leak personal details or table placements in the comparison export',()=>{
  const data=publicSnapshot(comp,5,400)
  expect(JSON.stringify(data)).not.toMatch(/private|T01/)
  expect(data.scenarios).toHaveLength(11)
  expect(data.k).toBe(5)
})
it('previews the full curve and resets without mutating results',()=>{
  const original=JSON.stringify(comp)
  render(<BudgetAdvisor saved={5} comp={comp} guests={400}/>)
  expect(screen.getByText('9 / 11')).toBeInTheDocument()
  fireEvent.change(screen.getByRole('slider'),{target:{value:12}})
  expect(screen.getAllByText('11 / 11')).toHaveLength(2)
  fireEvent.click(screen.getByText(/Saved limit 5/))
  expect(screen.getByText('7 / 11')).toBeInTheDocument()
  expect(JSON.stringify(comp)).toBe(original)
})
