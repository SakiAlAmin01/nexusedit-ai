import { z } from "zod";

// Mirrors backend/src/validators/identity_schemas.py exactly -- keep these
// in sync if the backend's validation rules change.

export const registerSchema = z
  .object({
    fullName: z.string().min(1, "Enter your name.").max(255),
    email: z.string().email("Enter a valid email address."),
    password: z
      .string()
      .min(10, "Password must be at least 10 characters.")
      .max(128, "Password must be under 128 characters."),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords don't match.",
    path: ["confirmPassword"],
  });

export type RegisterFormValues = z.infer<typeof registerSchema>;

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

export type LoginFormValues = z.infer<typeof loginSchema>;

export const mfaChallengeSchema = z.object({
  code: z.string().length(6, "Enter the 6-digit code from your authenticator app."),
});

export type MfaChallengeFormValues = z.infer<typeof mfaChallengeSchema>;
