import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type {
  UserProfileResponse,
  UserUpdate,
  PasswordChange,
} from "@/types"

export function useProfile() {
  return useQuery<UserProfileResponse>({
    queryKey: ["users", "me"],
    queryFn: () => apiClient.get<UserProfileResponse>("/api/v1/users/me"),
    staleTime: 5 * 60_000,
  })
}

export function useUpdateProfile() {
  const queryClient = useQueryClient()

  return useMutation<UserProfileResponse, Error, UserUpdate>({
    mutationFn: (data) =>
      apiClient.put<UserProfileResponse>("/api/v1/users/me", data),
    onSuccess: (updated) => {
      queryClient.setQueryData(["users", "me"], updated)
    },
  })
}

export function useChangePassword() {
  return useMutation<void, Error, PasswordChange>({
    mutationFn: (data) =>
      apiClient.put<void>("/api/v1/users/me/password", data),
  })
}
