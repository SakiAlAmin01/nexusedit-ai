import type { Metadata } from "next";
import { Inter, Inter_Tight } from "next/font/google";

import { QueryProvider } from "@/providers/query-provider";
import { ThemeProvider } from "@/context/theme-context";

import "./globals.css";

// Typography System (UI/UX Design Blueprint, Section 2): Inter for UI/body
// text, paired with a tighter-tracking display face for headings/marketing.
// Inter Tight is used as the display face — same type family as the spec's
// "Inter Display" intent (tighter tracking at large sizes), available as a
// distinct, optimizable Google font.
const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const interDisplay = Inter_Tight({
  subsets: ["latin"],
  variable: "--font-inter-display",
  weight: ["500", "600", "700"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "NexusEdit AI — Studio-quality background removal in seconds",
  description:
    "Remove backgrounds, generate new ones, and batch-process product photos with AI — built for people who edit images for a living.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <body className={`${inter.variable} ${interDisplay.variable} font-sans antialiased`}>
        <QueryProvider>
          <ThemeProvider>{children}</ThemeProvider>
        </QueryProvider>
      </body>
    </html>
  );
}
