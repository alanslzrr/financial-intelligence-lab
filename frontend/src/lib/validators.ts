import * as z from "zod"

// ---------------------------------------------------------------------------
// Auth schemas
// ---------------------------------------------------------------------------

export const loginSchema = z.object({
  email: z.email({ error: "Please enter a valid email address" }),
  password: z.string().min(1, { error: "Password is required" }),
})

export type LoginInput = z.infer<typeof loginSchema>

// Keep legacy alias for any existing consumers
export type LoginFormValues = LoginInput

export const registerSchema = z
  .object({
    full_name: z
      .string()
      .min(2, { error: "Full name must be at least 2 characters" })
      .max(100, { error: "Full name must be at most 100 characters" }),
    email: z.email({ error: "Please enter a valid email address" }),
    password: z
      .string()
      .min(8, { error: "Password must be at least 8 characters" })
      .max(100, { error: "Password must be at most 100 characters" })
      .refine((v) => /[A-Z]/.test(v), {
        error: "Password must contain at least one uppercase letter",
      })
      .refine((v) => /[a-z]/.test(v), {
        error: "Password must contain at least one lowercase letter",
      })
      .refine((v) => /\d/.test(v), {
        error: "Password must contain at least one number",
      }),
    confirm_password: z.string().min(1, { error: "Please confirm your password" }),
  })
  .refine((data) => data.password === data.confirm_password, {
    error: "Passwords do not match",
    path: ["confirm_password"],
  })

export type RegisterInput = z.infer<typeof registerSchema>

// Keep legacy alias
export type RegisterFormValues = RegisterInput

// ---------------------------------------------------------------------------
// Portfolio schemas
// ---------------------------------------------------------------------------

export const portfolioCreateSchema = z.object({
  name: z
    .string()
    .min(1, { error: "Portfolio name is required" })
    .max(100, { error: "Portfolio name must be at most 100 characters" }),
  description: z
    .string()
    .max(500, { error: "Description must be at most 500 characters" })
    .optional(),
  base_currency: z
    .string()
    .length(3, { error: "Currency must be a 3-letter ISO code (e.g. USD)" })
    .toUpperCase(),
})

export type PortfolioCreateInput = z.infer<typeof portfolioCreateSchema>

// ---------------------------------------------------------------------------
// Operation schemas
// ---------------------------------------------------------------------------

const positiveDecimalString = z
  .string()
  .min(1, { error: "This field is required" })
  .refine(
    (val) => {
      const n = parseFloat(val)
      return !isNaN(n) && n > 0
    },
    { error: "Must be a positive number" }
  )

export const operationCreateSchema = z.object({
  portfolio_id: z.string().min(1, { error: "Portfolio is required" }),
  asset_symbol: z
    .string()
    .min(1, { error: "Asset symbol is required" })
    .max(20, { error: "Symbol must be at most 20 characters" })
    .toUpperCase(),
  operation_type: z.enum(["BUY", "SELL"], {
    error: "Operation type must be BUY or SELL",
  }),
  quantity: positiveDecimalString,
  price: positiveDecimalString,
  fees: z
    .string()
    .min(1, { error: "Fees are required (use 0 if none)" })
    .refine(
      (val) => {
        const n = parseFloat(val)
        return !isNaN(n) && n >= 0
      },
      { error: "Fees must be 0 or greater" }
    ),
  operation_date: z
    .string()
    .min(1, { error: "Operation date is required" })
    .refine((val) => !isNaN(Date.parse(val)), {
      error: "Must be a valid date",
    }),
  notes: z
    .string()
    .max(500, { error: "Notes must be at most 500 characters" })
    .optional()
    .nullable(),
})

export type OperationCreateInput = z.infer<typeof operationCreateSchema>

// ---------------------------------------------------------------------------
// Password change schema
// ---------------------------------------------------------------------------

export const passwordChangeSchema = z
  .object({
    current_password: z
      .string()
      .min(1, { error: "Current password is required" }),
    new_password: z
      .string()
      .min(8, { error: "New password must be at least 8 characters" })
      .max(100, { error: "New password must be at most 100 characters" })
      .refine((v) => /[A-Z]/.test(v), {
        error: "New password must contain at least one uppercase letter",
      })
      .refine((v) => /[a-z]/.test(v), {
        error: "New password must contain at least one lowercase letter",
      })
      .refine((v) => /\d/.test(v), {
        error: "New password must contain at least one number",
      }),
    confirm_new_password: z.string(),
  })
  .refine((data) => data.new_password === data.confirm_new_password, {
    error: "New passwords do not match",
    path: ["confirm_new_password"],
  })
  .refine((data) => data.current_password !== data.new_password, {
    error: "New password must differ from current password",
    path: ["new_password"],
  })

export type PasswordChangeInput = z.infer<typeof passwordChangeSchema>

// ---------------------------------------------------------------------------
// Profile update schema
// ---------------------------------------------------------------------------

export const profileUpdateSchema = z.object({
  full_name: z
    .string()
    .min(2, { error: "Full name must be at least 2 characters" })
    .max(100, { error: "Full name must be at most 100 characters" })
    .optional(),
  currency: z
    .string()
    .length(3, { error: "Currency must be a 3-letter ISO code (e.g. USD)" })
    .toUpperCase()
    .optional(),
  timezone: z
    .string()
    .min(1, { error: "Timezone is required" })
    .optional(),
  language: z
    .string()
    .min(2, { error: "Language code must be at least 2 characters" })
    .max(10, { error: "Language code must be at most 10 characters" })
    .optional(),
  preferences: z.record(z.string(), z.unknown()).optional(),
})

export type ProfileUpdateInput = z.infer<typeof profileUpdateSchema>
