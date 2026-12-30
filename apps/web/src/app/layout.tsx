import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "NEXORA — Intelligence for Better Investing",
    template: "%s | NEXORA",
  },
  description:
    "Understand every stock. Before you invest. AI-powered Indian equity research and investment intelligence foundation for NSE and BSE listed companies.",
  applicationName: "NEXORA",
};

export const viewport: Viewport = {
  themeColor: "#080A0F",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="bg-background text-foreground antialiased">{children}</body>
    </html>
  );
}
