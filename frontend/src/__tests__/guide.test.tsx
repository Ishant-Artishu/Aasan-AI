import {fireEvent, render, screen,cleanup} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import {it, expect,vi} from 'vitest'
import {StudioGuide} from '../components/StudioGuide'
it('visits six event views and closes the guide',()=>{
  const scroll=vi.spyOn(window,'scrollTo').mockImplementation(()=>{})
  render(<MemoryRouter initialEntries={['/events/A']}><StudioGuide eventId="A" disabled={false}/></MemoryRouter>)
  fireEvent.click(screen.getByRole('button',{name:/Guide/}))
  for(let i=0;i<5;i++) fireEvent.click(screen.getByText('Next'))
  expect(screen.getByText('Keep a copy')).toBeInTheDocument()
  fireEvent.click(screen.getByText('Finish'))
  expect(screen.queryByText('Keep a copy')).toBeNull()
  scroll.mockRestore()
  cleanup()
})
