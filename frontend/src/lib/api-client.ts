import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  isTokenExpired,
  storeTokens,
} from "./auth"

// ---------------------------------------------------------------------------
// Error type
// ---------------------------------------------------------------------------

export class ApiError extends Error {
  constructor(
    public readonly statusCode: number,
    message: string
  ) {
    super(message)
    this.name = "ApiError"
  }
}

// ---------------------------------------------------------------------------
// Internal request options
// ---------------------------------------------------------------------------

interface RequestOptions {
  headers?: Record<string, string>
  params?: Record<string, string | number | boolean | undefined | null>
  body?: unknown
  isFormData?: boolean
  /** Skip auth header injection (used internally for refresh calls). */
  skipAuth?: boolean
}

// ---------------------------------------------------------------------------
// ApiClient
// ---------------------------------------------------------------------------

class ApiClient {
  private readonly baseUrl: string

  /**
   * When a token refresh is already in flight, all concurrent requests share
   * this single promise instead of issuing multiple refresh calls.
   */
  private refreshPromise: Promise<void> | null = null

  constructor() {
    this.baseUrl =
      (typeof process !== "undefined" &&
        process.env?.NEXT_PUBLIC_API_URL) ||
      "http://localhost:8000"
  }

  // -------------------------------------------------------------------------
  // Token refresh
  // -------------------------------------------------------------------------

  private async refreshTokens(): Promise<void> {
    if (this.refreshPromise) return this.refreshPromise

    this.refreshPromise = (async () => {
      const refresh = getRefreshToken()
      if (!refresh) {
        clearTokens()
        throw new ApiError(401, "No refresh token available")
      }

      const response = await fetch(
        `${this.baseUrl}/api/v1/auth/refresh`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refresh }),
        }
      )

      if (!response.ok) {
        clearTokens()
        throw new ApiError(401, "Session expired. Please sign in again.")
      }

      const data = await response.json()
      storeTokens(data.access_token, data.refresh_token, data.expires_in)
    })().finally(() => {
      this.refreshPromise = null
    })

    return this.refreshPromise
  }

  // -------------------------------------------------------------------------
  // Core request method
  // -------------------------------------------------------------------------

  private async _request<T>(
    method: string,
    endpoint: string,
    options: RequestOptions = {}
  ): Promise<T> {
    const { headers = {}, params, body, isFormData = false, skipAuth = false } =
      options

    // Proactively refresh if the access token has expired.
    if (!skipAuth) {
      const token = getAccessToken()
      if (token && isTokenExpired()) {
        await this.refreshTokens()
      }
    }

    // Build URL with optional query params.
    let url = `${this.baseUrl}${endpoint}`
    if (params) {
      const qs = new URLSearchParams()
      for (const [key, value] of Object.entries(params)) {
        if (value !== undefined && value !== null) {
          qs.set(key, String(value))
        }
      }
      const queryString = qs.toString()
      if (queryString) url = `${url}?${queryString}`
    }

    // Build request init.
    const requestHeaders: Record<string, string> = { ...headers }

    if (!skipAuth) {
      const token = getAccessToken()
      if (token) requestHeaders["Authorization"] = `Bearer ${token}`
    }

    if (!isFormData) {
      requestHeaders["Content-Type"] = "application/json"
    }

    const init: RequestInit = {
      method,
      headers: requestHeaders,
    }

    if (body !== undefined) {
      init.body = isFormData ? (body as FormData) : JSON.stringify(body)
    }

    // Execute the request.
    let response = await fetch(url, init)

    // On 401, attempt one token refresh and retry.
    if (response.status === 401 && !skipAuth) {
      try {
        await this.refreshTokens()
      } catch {
        clearTokens()
        throw new ApiError(401, "Session expired. Please sign in again.")
      }

      const newToken = getAccessToken()
      if (newToken) requestHeaders["Authorization"] = `Bearer ${newToken}`

      response = await fetch(url, { ...init, headers: requestHeaders })
    }

    // Handle non-2xx responses.
    if (!response.ok) {
      let message = `Request failed with status ${response.status}`
      try {
        const errBody = await response.json()
        if (errBody?.detail) {
          if (typeof errBody.detail === "string") {
            message = errBody.detail
          } else if (Array.isArray(errBody.detail)) {
            // Pydantic validation errors — extract human-readable messages
            message = errBody.detail
              .map((e: { msg?: string }) => {
                const msg = e.msg ?? ""
                // Strip "Value error, " prefix that Pydantic prepends
                return msg.replace(/^Value error,\s*/i, "")
              })
              .join(". ")
          } else {
            message = JSON.stringify(errBody.detail)
          }
        } else if (errBody?.message) {
          message = errBody.message
        }
      } catch {
        // response body was not JSON — keep the default message
      }
      throw new ApiError(response.status, message)
    }

    // 204 No Content — return undefined cast to T.
    if (response.status === 204) {
      return undefined as unknown as T
    }

    return response.json() as Promise<T>
  }

  // -------------------------------------------------------------------------
  // Public HTTP helpers
  // -------------------------------------------------------------------------

  get<T>(
    endpoint: string,
    options?: Omit<RequestOptions, "body">
  ): Promise<T> {
    return this._request<T>("GET", endpoint, options)
  }

  post<T>(
    endpoint: string,
    body?: unknown,
    options?: Omit<RequestOptions, "body">
  ): Promise<T> {
    return this._request<T>("POST", endpoint, { ...options, body })
  }

  put<T>(
    endpoint: string,
    body?: unknown,
    options?: Omit<RequestOptions, "body">
  ): Promise<T> {
    return this._request<T>("PUT", endpoint, { ...options, body })
  }

  del<T>(
    endpoint: string,
    options?: Omit<RequestOptions, "body">
  ): Promise<T> {
    return this._request<T>("DELETE", endpoint, options)
  }

  upload<T>(
    endpoint: string,
    formData: FormData,
    options?: Omit<RequestOptions, "body" | "isFormData">
  ): Promise<T> {
    return this._request<T>("POST", endpoint, {
      ...options,
      body: formData,
      isFormData: true,
    })
  }
}

// ---------------------------------------------------------------------------
// Singleton export
// ---------------------------------------------------------------------------

export const apiClient = new ApiClient()
