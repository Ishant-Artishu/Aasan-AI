import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { EventShell } from './components/layout/EventShell'
import { Certificate } from './pages/Certificate'
import { Dashboard } from './pages/Dashboard'
import { GuestManager } from './pages/GuestManager'
import { LandingPage } from './pages/LandingPage'
import { LiveControl } from './pages/LiveControl'
import { ResilienceLab } from './pages/ResilienceLab'
import { VenueDesigner } from './pages/VenueDesigner'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 1,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/events/:eventId" element={<EventShell />}>
            <Route index element={<Dashboard />} />
            <Route path="guests" element={<GuestManager />} />
            <Route path="venue" element={<VenueDesigner />} />
            <Route path="resilience" element={<ResilienceLab />} />
            <Route path="live" element={<LiveControl />} />
            <Route path="certificate" element={<Certificate />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}

export default App
