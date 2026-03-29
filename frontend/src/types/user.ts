export interface UserProfileData {
  currency: string
  timezone: string
  language: string
  preferences: Record<string, unknown>
}

export interface UserResponse {
  id: string
  email: string
  full_name: string
  is_active: boolean
  is_verified: boolean
  created_at: string
  updated_at: string
}

export interface UserProfileResponse extends UserResponse {
  profile: UserProfileData | null
}

export interface UserUpdate {
  full_name?: string
  currency?: string
  timezone?: string
  language?: string
  preferences?: Record<string, unknown>
}

export interface PasswordChange {
  current_password: string
  new_password: string
}
