import { type ReactNode, useState } from 'react'
import { accessToken, invalidConfig, login, protectedStudio, signOut } from '../services/session'

export function OrganizerLogin({children}: {children: ReactNode}) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [challenge, setChallenge] = useState<{username: string; session: string}>()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  if (!protectedStudio) return <>{children}</>
  if (invalidConfig) return <p>Missing AWS settings. Publish the frontend again using the stack outputs.</p>
  if (accessToken()) return <>
    {children}
    <button onClick={signOut} className="no-print fixed bottom-3 left-3 z-40 rounded-lg border border-gold/50 bg-white px-3 py-2 text-xs text-burgundy shadow">Sign out</button>
  </>
  return <main className="grid min-h-screen place-items-center bg-ivory p-5">
    <form className="w-full max-w-md space-y-5 rounded-2xl border border-gold/40 bg-white p-8 shadow-sm"
      onSubmit={async e => {
        e.preventDefault()
        setPending(true)
        setError('')
        try {
          const next = await login(email, password, challenge)
          if (next) setChallenge(next)
          else window.location.reload()
        } catch (err) {
          setError(err instanceof Error ? err.message : 'Sign-in failed.')
        } finally {setPending(false); setPassword('')}
      }}>
      <p className="text-sm font-bold tracking-widest text-burgundy">AASAN AI</p>
      <h1 className="font-serif text-3xl text-burgundy">{challenge ? 'Choose a new password' : 'Organizer sign-in'}</h1>
      <p className="text-sm text-charcoal/70">{challenge ? 'Use 12 or more characters with uppercase and lowercase letters, a digit and a symbol.' : 'For your first visit, enter the email and temporary password from your invitation.'}</p>
      <label className="block text-sm">Email
        <input required autoComplete="username" type="email" disabled={!!challenge} className="mt-1 w-full rounded-lg border p-3" value={email} onChange={e=>setEmail(e.target.value)}/>
      </label>
      <label className="block text-sm">{challenge ? 'New password' : 'Password'}
        <input required autoComplete={challenge ? 'new-password' : 'current-password'} type="password" className="mt-1 w-full rounded-lg border p-3" value={password} onChange={e=>setPassword(e.target.value)}/>
      </label>
      {error && <p role="alert" className="text-sm text-critical">{error}</p>}
      <button disabled={pending} type="submit" className="w-full rounded-lg bg-burgundy py-3 font-semibold text-white">{pending ? 'Signing in…' : challenge ? 'Save and continue' : 'Sign in'}</button>
    </form>
  </main>
}
