export interface User {
  id: string
  email: string
  full_name: string
}

export interface PortfolioResponse {
  id: string
  name: string
  description?: string
  created_at: string
}

export interface AuthContextValue {
  user: User | null
  isAuthenticated: boolean
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, full_name: string, password: string) => Promise<void>
  logout: () => void
}
