import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Badge, Card } from '../components/ui/Card'

describe('UI primitives', () => {
  it('renders Card and Badge variants', () => {
    render(
      <Card>
        <Badge variant="emerald">VERIFIED</Badge>
        <span>Sharma Wedding</span>
      </Card>
    )
    expect(screen.getByText('VERIFIED')).toBeInTheDocument()
    expect(screen.getByText('Sharma Wedding')).toBeInTheDocument()
  })
})
