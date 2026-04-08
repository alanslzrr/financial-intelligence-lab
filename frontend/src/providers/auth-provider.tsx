"use client"

import * as React from "react"
import { apiClient, ApiError } from "@/lib/api-client"
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  storeTokens,
} from "@/lib/auth"
import type { UserProfileResponse } from "@/types"
import type { UserLogin, UserRegister, TokenResponse } from "@/types"

// ---------------------------------------------------------------------------
// Context shape
// ---------------------------------------------------------------------------

export interface AuthContextValue {
  user: UserProfileResponse | null
  isAuthenticated: boolean
  isLoading: boolean
  login: (credentials: UserLogin) => Promise<void>
  register: (data: UserRegister) => Promise<void>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = React.createContext<AuthContextValue | null>(null)

// ---------------------------------------------------------------------------
// Provider
// ---------------------------------------------------------------------------

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<UserProfileResponse | null>(null)
  const [isLoading, setIsLoading] = React.useState(true)

  // Fetch the current user profile from the API. Called on mount and after
  // mutations that may change the user record.
  const refreshUser = React.useCallback(async () => {
    const token = getAccessToken()
    if (!token) {
      setUser(null)
      return
    }
    try {
      const profile = await apiClient.get<UserProfileResponse>(
        "/api/v1/users/me"
      )
      setUser(profile)
    } catch (err) {
      if (err instanceof ApiError && err.statusCode === 401) {
        clearTokens()
        setUser(null)
      }
      // For other errors (network, 5xx) keep the current user state.
    }
  }, [])

  // On mount I only try to hydrate when at least one token exists, but the
  // actual profile fetch still needs an access token to succeed.
  React.useEffect(() => {
    const token = getAccessToken()
    const refresh = getRefreshToken()

    if (!token && !refresh) {
      setIsLoading(false)
      return
    }

    refreshUser().finally(() => setIsLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // ---------------------------------------------------------------------------
  // login
  // ---------------------------------------------------------------------------

  const login = React.useCallback(
    async (credentials: UserLogin) => {
      const tokens = await apiClient.post<TokenResponse>(
        "/api/v1/auth/login",
        credentials,
        { skipAuth: true } as Parameters<typeof apiClient.post>[2]
      )
      storeTokens(tokens.access_token, tokens.refresh_token, tokens.expires_in)
      await refreshUser()
    },
    [refreshUser]
  )

  // ---------------------------------------------------------------------------
  // register
  // ---------------------------------------------------------------------------

  const register = React.useCallback(
    async (data: UserRegister) => {
      const tokens = await apiClient.post<TokenResponse>(
        "/api/v1/auth/register",
        data,
        { skipAuth: true } as Parameters<typeof apiClient.post>[2]
      )
      storeTokens(tokens.access_token, tokens.refresh_token, tokens.expires_in)
      await refreshUser()
    },
    [refreshUser]
  )

  // ---------------------------------------------------------------------------
  // logout
  // ---------------------------------------------------------------------------

  const logout = React.useCallback(() => {
    clearTokens()
    setUser(null)
  }, [])

  // ---------------------------------------------------------------------------
  // Context value
  // ---------------------------------------------------------------------------

  const value: AuthContextValue = React.useMemo(
    () => ({
      user,
      isAuthenticated: user !== null,
      isLoading,
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, isLoading, login, register, logout, refreshUser]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext)
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider")
  }
  return ctx
}
