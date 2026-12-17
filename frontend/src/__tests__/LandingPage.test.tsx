import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { LandingPage } from '../pages/LandingPage'

vi.mock('../services/api', () => ({
  api: {
    listEvents: vi.fn().mockResolvedValue([]),
    createDemoEvent: vi.fn(),
    createEvent: vi.fn(),
  },
}))

describe('LandingPage', () => {
  it('renders headline and 400-Guest Wedding CTA', () => {
    const qc = new QueryClient()
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </QueryClientProvider>
    )
    expect(screen.getByText(/Beautiful celebrations\. Unbreakable seating plans\./i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Try a 400-Guest Wedding/i })).toBeInTheDocument()
    expect(screen.getByText(/Two Identical Weddings — Live Preview/i)).toBeInTheDocument()
  })
})
