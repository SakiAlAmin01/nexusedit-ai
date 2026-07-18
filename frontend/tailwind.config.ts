import type { Config } from "tailwindcss";

// Every value below is sourced directly from the UI/UX Design System
// Blueprint (Section 2: Color System, Typography, Spacing, Grid, Radius).
// Colors reference CSS custom properties defined in app/globals.css so the
// same Tailwind classes (e.g., bg-primary-500) resolve to the correct
// light/dark value automatically via the [data-theme] attribute.
const config: Config = {
  darkMode: ["selector", '[data-theme="dark"]'],
  content: ["./app/**/*.{ts,tsx}", "./features/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./layouts/**/*.{ts,tsx}"],
  theme: {
    screens: {
      xs: "0px",
      sm: "640px",
      md: "768px",
      lg: "1024px",
      xl: "1280px",
      "2xl": "1536px",
    },
    extend: {
      colors: {
        primary: {
          100: "var(--color-primary-100)",
          500: "var(--color-primary-500)",
          600: "var(--color-primary-600)",
        },
        secondary: {
          100: "var(--color-secondary-100)",
          500: "var(--color-secondary-500)",
        },
        accent: {
          generative: "var(--color-accent-generative)",
        },
        neutral: {
          0: "var(--color-neutral-0)",
          50: "var(--color-neutral-50)",
          100: "var(--color-neutral-100)",
          300: "var(--color-neutral-300)",
          500: "var(--color-neutral-500)",
        },
        surface: {
          chrome: "var(--color-surface-chrome)",
        },
        background: {
          app: "var(--color-background-app)",
        },
        border: {
          DEFAULT: "var(--color-border-default)",
          focus: "var(--color-border-focus)",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        display: ["var(--font-inter-display)", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
      fontSize: {
        h1: ["clamp(28px, 4vw, 40px)", { lineHeight: "48px", letterSpacing: "-0.02em", fontWeight: "600" }],
        h2: ["clamp(24px, 3vw, 32px)", { lineHeight: "40px", letterSpacing: "-0.02em", fontWeight: "600" }],
        h3: ["24px", { lineHeight: "32px", fontWeight: "600" }],
        h4: ["20px", { lineHeight: "28px", fontWeight: "600" }],
        h5: ["16px", { lineHeight: "24px", fontWeight: "600" }],
        "body-lg": ["16px", { lineHeight: "24px", fontWeight: "400" }],
        "body-base": ["14px", { lineHeight: "20px", fontWeight: "400" }],
        "body-sm": ["13px", { lineHeight: "18px", fontWeight: "400" }],
        caption: ["12px", { lineHeight: "16px", fontWeight: "500", letterSpacing: "0.01em" }],
      },
      spacing: {
        "1": "4px",
        "2": "8px",
        "3": "12px",
        "4": "16px",
        "5": "20px",
        "6": "24px",
        "8": "32px",
        "10": "40px",
        "12": "48px",
        "16": "64px",
        "20": "80px",
      },
      borderRadius: {
        sm: "6px",
        md: "10px",
        lg: "16px",
        xl: "24px",
        full: "9999px",
      },
      boxShadow: {
        raised: "var(--shadow-raised)",
        overlay: "var(--shadow-overlay)",
        modal: "var(--shadow-modal)",
        floating: "var(--shadow-floating)",
      },
      maxWidth: {
        desktop: "1280px",
        "ultra-wide": "1440px",
      },
    },
  },
  plugins: [],
};

export default config;
