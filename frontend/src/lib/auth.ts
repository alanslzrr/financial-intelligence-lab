const ACCESS_TOKEN_KEY = "access_token"
const REFRESH_TOKEN_KEY = "refresh_token"
const TOKEN_EXPIRES_AT_KEY = "token_expires_at"

/**
 * Persist tokens to localStorage.
 * @param access     The JWT access token string.
 * @param refresh    The JWT refresh token string.
 * @param expiresIn  Lifetime of the access token in seconds.
 */
export function storeTokens(
  access: string,
  refresh: string,
  expiresIn: number
): void {
  const expiresAt = Date.now() + expiresIn * 1000
  localStorage.setItem(ACCESS_TOKEN_KEY, access)
  localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  localStorage.setItem(TOKEN_EXPIRES_AT_KEY, String(expiresAt))
}

/**
 * Retrieve the stored access token, or null if absent.
 */
export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY)
}

/**
 * Retrieve the stored refresh token, or null if absent.
 */
export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

/**
 * Returns true when the stored access token is absent or past its expiry.
 * A 30-second buffer is applied so tokens are refreshed proactively.
 */
export function isTokenExpired(): boolean {
  const raw = localStorage.getItem(TOKEN_EXPIRES_AT_KEY)
  if (!raw) return true
  const expiresAt = parseInt(raw, 10)
  if (isNaN(expiresAt)) return true
  const BUFFER_MS = 30_000
  return Date.now() >= expiresAt - BUFFER_MS
}

/**
 * Remove all auth tokens from localStorage.
 */
export function clearTokens(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY)
  localStorage.removeItem(REFRESH_TOKEN_KEY)
  localStorage.removeItem(TOKEN_EXPIRES_AT_KEY)
}
