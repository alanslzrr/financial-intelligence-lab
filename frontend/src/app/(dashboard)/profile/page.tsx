"use client"

import * as React from "react"
import { toast } from "sonner"
import { useProfile, useUpdateProfile, useChangePassword } from "@/hooks/use-user"
import { PageHeader } from "@/components/shared/page-header"
import { ErrorAlert } from "@/components/shared/error-alert"
import { Skeleton } from "@/components/ui/skeleton"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
} from "@/components/ui/card"
import type { UserUpdate, PasswordChange } from "@/types"

// ---------------------------------------------------------------------------
// Edit profile form
// ---------------------------------------------------------------------------

interface EditProfileFormProps {
  initialValues: {
    full_name: string
    currency: string
    timezone: string
    language: string
  }
}

function EditProfileForm({ initialValues }: EditProfileFormProps) {
  const [values, setValues] = React.useState(initialValues)
  const { mutate: updateProfile, isPending, error } = useUpdateProfile()

  function handleChange(field: keyof typeof values) {
    return (e: React.ChangeEvent<HTMLInputElement>) =>
      setValues((prev) => ({ ...prev, [field]: e.target.value }))
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const payload: UserUpdate = {
      full_name: values.full_name || undefined,
      currency: values.currency || undefined,
      timezone: values.timezone || undefined,
      language: values.language || undefined,
    }
    updateProfile(payload, {
      onSuccess: () => toast.success("Profile updated"),
      onError: (err) => toast.error(err.message),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Edit Profile</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          {error && <ErrorAlert message={error.message} />}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="full_name">Full Name</Label>
              <Input
                id="full_name"
                value={values.full_name}
                onChange={handleChange("full_name")}
                placeholder="Your full name"
                autoComplete="name"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="currency">Currency</Label>
              <Input
                id="currency"
                value={values.currency}
                onChange={handleChange("currency")}
                placeholder="USD"
                maxLength={10}
                className="font-mono"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="timezone">Timezone</Label>
              <Input
                id="timezone"
                value={values.timezone}
                onChange={handleChange("timezone")}
                placeholder="UTC"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="language">Language</Label>
              <Input
                id="language"
                value={values.language}
                onChange={handleChange("language")}
                placeholder="en"
                maxLength={10}
              />
            </div>
          </div>

          <div className="flex justify-end">
            <Button type="submit" disabled={isPending}>
              {isPending ? "Saving…" : "Save changes"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

// ---------------------------------------------------------------------------
// Change password form
// ---------------------------------------------------------------------------

interface PasswordFormState {
  current_password: string
  new_password: string
  confirm_password: string
}

function ChangePasswordForm() {
  const [values, setValues] = React.useState<PasswordFormState>({
    current_password: "",
    new_password: "",
    confirm_password: "",
  })
  const [validationError, setValidationError] = React.useState("")
  const { mutate: changePassword, isPending, error } = useChangePassword()

  function handleChange(field: keyof PasswordFormState) {
    return (e: React.ChangeEvent<HTMLInputElement>) => {
      setValidationError("")
      setValues((prev) => ({ ...prev, [field]: e.target.value }))
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()

    if (values.new_password !== values.confirm_password) {
      setValidationError("New passwords do not match.")
      return
    }

    if (values.new_password.length < 8) {
      setValidationError("New password must be at least 8 characters.")
      return
    }

    const payload: PasswordChange = {
      current_password: values.current_password,
      new_password: values.new_password,
    }

    changePassword(payload, {
      onSuccess: () => {
        toast.success("Password changed successfully")
        setValues({ current_password: "", new_password: "", confirm_password: "" })
      },
      onError: (err) => toast.error(err.message),
    })
  }

  const displayError = validationError || error?.message

  return (
    <Card>
      <CardHeader>
        <CardTitle>Change Password</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          {displayError && <ErrorAlert message={displayError} />}

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="current_password">Current Password</Label>
            <Input
              id="current_password"
              type="password"
              value={values.current_password}
              onChange={handleChange("current_password")}
              placeholder="••••••••"
              autoComplete="current-password"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="new_password">New Password</Label>
            <Input
              id="new_password"
              type="password"
              value={values.new_password}
              onChange={handleChange("new_password")}
              placeholder="••••••••"
              autoComplete="new-password"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="confirm_password">Confirm New Password</Label>
            <Input
              id="confirm_password"
              type="password"
              value={values.confirm_password}
              onChange={handleChange("confirm_password")}
              placeholder="••••••••"
              autoComplete="new-password"
            />
          </div>

          <div className="flex justify-end">
            <Button
              type="submit"
              disabled={
                isPending ||
                !values.current_password ||
                !values.new_password ||
                !values.confirm_password
              }
            >
              {isPending ? "Changing…" : "Change password"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function ProfilePage() {
  const { data: profile, isLoading, error } = useProfile()

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Profile" />

      {isLoading && (
        <div className="flex flex-col gap-4">
          <Skeleton className="h-32 w-full rounded-xl" />
          <Skeleton className="h-64 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
        </div>
      )}

      {error && !isLoading && <ErrorAlert message={error.message} />}

      {profile && !isLoading && (
        <>
          {/* User info */}
          <Card>
            <CardHeader>
              <CardTitle>Account</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <div className="flex flex-col gap-0.5">
                <span className="text-xs text-muted-foreground uppercase tracking-wide">
                  Email
                </span>
                <span className="font-mono text-sm">{profile.email}</span>
              </div>
              {profile.full_name && (
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs text-muted-foreground uppercase tracking-wide">
                    Name
                  </span>
                  <span className="text-sm">{profile.full_name}</span>
                </div>
              )}
              <div className="flex items-center gap-2 pt-1">
                <Badge variant={profile.is_active ? "secondary" : "outline"}>
                  {profile.is_active ? "Active" : "Inactive"}
                </Badge>
                <Badge variant={profile.is_verified ? "secondary" : "outline"}>
                  {profile.is_verified ? "Verified" : "Unverified"}
                </Badge>
              </div>
            </CardContent>
          </Card>

          {/* Edit profile */}
          <EditProfileForm
            initialValues={{
              full_name: profile.full_name ?? "",
              currency: profile.profile?.currency ?? "",
              timezone: profile.profile?.timezone ?? "",
              language: profile.profile?.language ?? "",
            }}
          />

          {/* Change password */}
          <ChangePasswordForm />
        </>
      )}
    </div>
  )
}
