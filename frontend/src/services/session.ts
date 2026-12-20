const client = import.meta.env.VITE_COGNITO_CLIENT_ID
const region = import.meta.env.VITE_COGNITO_REGION
const apiUrl = import.meta.env.VITE_API_URL
export const protectedStudio = Boolean(client)
export const invalidConfig = protectedStudio &&
  (!/^[a-z]{2}-[a-z]+-\d$/.test(region || '') || !apiUrl?.startsWith('https://'))
const sessionKey = 'aasan.' + client

export function signOut() {
  sessionStorage.removeItem(sessionKey)
  window.location.replace('/')
}

export function accessToken() {
  if (!protectedStudio) return null
  const item = JSON.parse(sessionStorage.getItem(sessionKey) || 'null')
  return item?.until > Date.now() ? item.token as string : null
}

async function cognito(operation: string, params: object) {
  if (invalidConfig) throw new Error('Check the Cognito and API build settings.')
  const r = await fetch('https://cognito-idp.' + region + '.amazonaws.com/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-amz-json-1.1',
      'X-Amz-Target': 'AWSCognitoIdentityProviderService.' + operation },
    body: JSON.stringify({ClientId: client, ...params})
  })
  const body = await r.json()
  if (!r.ok) throw new Error(body.message || 'Sign-in failed. Check your invitation.')
  return body
}

export async function login(email: string, password: string,
    challenge?: { username: string; session: string }) {
  const result = challenge
    ? await cognito('RespondToAuthChallenge', {
        ChallengeName: 'NEW_PASSWORD_REQUIRED', Session: challenge.session,
        ChallengeResponses: {USERNAME: challenge.username, NEW_PASSWORD: password}
      })
    : await cognito('InitiateAuth', {AuthFlow: 'USER_PASSWORD_AUTH',
        AuthParameters: {USERNAME: email.trim(), PASSWORD: password}})
  if (result.ChallengeName === 'NEW_PASSWORD_REQUIRED') {
    return { username: result.ChallengeParameters?.USER_ID_FOR_SRP ||
      result.ChallengeParameters?.USERNAME || email.trim(), session: result.Session }
  }
  const auth = result.AuthenticationResult
  if (!auth?.AccessToken) throw new Error('This account requires an additional sign-in step. Contact the organizer.')
  sessionStorage.setItem(sessionKey, JSON.stringify({
    token: auth.AccessToken, until: Date.now() + (auth.ExpiresIn - 30) * 1000
  }))
  return undefined
}
