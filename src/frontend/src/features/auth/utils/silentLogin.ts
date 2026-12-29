// Silent OIDC login against Keycloak is disabled in HopRo so unauthenticated
// visitors on localhost, ngrok, or external hosts never redirect to port 8083.
export const canAttemptSilentLogin = () => false

export const attemptSilentLogin = (_retryIntervalInSeconds: number) => false
