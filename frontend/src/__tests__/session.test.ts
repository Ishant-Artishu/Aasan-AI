import { afterEach, expect, it, vi } from 'vitest'

afterEach(() => {
  sessionStorage.clear()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.useRealTimers()
  vi.resetModules()
})

it('completes an organizer invitation and expires the access token', async () => {
  vi.useFakeTimers()
  vi.stubEnv('VITE_COGNITO_CLIENT_ID', 'demo')
  vi.stubEnv('VITE_COGNITO_REGION', 'ap-southeast-2')
  vi.stubEnv('VITE_API_URL', 'https://api.example.org')
  const mock = vi.fn()
    .mockResolvedValueOnce({ok:true, json: async () => ({ChallengeName:'NEW_PASSWORD_REQUIRED',
      ChallengeParameters:{USER_ID_FOR_SRP:'organizer'}, Session:'s'})})
    .mockResolvedValueOnce({ok:true, json: async () => ({AuthenticationResult:{
      AccessToken:'short-lived', ExpiresIn:60}})})
  vi.stubGlobal('fetch', mock)
  const session = await import('../services/session')
  const next = await session.login('me@example.org','temporary')
  expect(next).toEqual({username:'organizer',session:'s'})
  expect(session.accessToken()).toBeNull()
  await session.login('me@example.org','new',next)
  expect(JSON.parse(mock.mock.calls[1][1].body).ChallengeResponses.USERNAME).toBe('organizer')
  expect(session.accessToken()).toBe('short-lived')
  vi.advanceTimersByTime(61000)
  expect(session.accessToken()).toBeNull()
})

it('rejects incomplete cloud settings before sending a password', async () => {
  vi.stubEnv('VITE_COGNITO_CLIENT_ID', 'demo')
  vi.stubEnv('VITE_API_URL', 'http://api.example.org')
  const mock = vi.fn()
  vi.stubGlobal('fetch', mock)
  const session = await import('../services/session')
  await expect(session.login('me@example.org','temporary')).rejects.toThrow('settings')
  expect(mock).not.toHaveBeenCalled()
})
