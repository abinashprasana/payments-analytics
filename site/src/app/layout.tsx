import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./globals.css";

import { publicConfig } from "@/lib/config";

const displayFont = localFont({
  src: "../../node_modules/@fontsource/faculty-glyphic/files/faculty-glyphic-latin-400-normal.woff2",
  weight: "400",
  display: "swap",
  variable: "--font-faculty",
});

// Loaded like the headline face, so it is preloaded and its fallback is sized to
// match. Otherwise the hero text re-wraps when the font lands.
const bodyFont = localFont({
  src: "../../node_modules/@fontsource-variable/ibm-plex-sans/files/ibm-plex-sans-latin-wght-normal.woff2",
  weight: "100 700",
  display: "swap",
  variable: "--font-plex",
});

const title =
  "The Settlement Gap: why completed payments go unreconciled, and the workbench that finds them";
const description =
  "I traced why completed payments stop matching the money that arrives, then built a workbench that does the same check live.";

export const metadata: Metadata = {
  metadataBase: new URL(publicConfig.siteUrl),
  title,
  description,
  applicationName: "The Settlement Gap",
  authors: [{ name: "Abinash Prasana", url: publicConfig.repositoryUrl }],
  creator: "Abinash Prasana",
  category: "Data analytics",
  keywords: [
    "payment analytics",
    "SQL portfolio",
    "settlement reconciliation",
    "Streamlit workbench",
    "PostgreSQL analytics",
    "financial data visualization",
  ],
  icons: {
    icon: [
      {
        url: `${publicConfig.siteUrl}/brand/settlement-gap-tab.svg`,
        type: "image/svg+xml",
      },
    ],
  },
  alternates: { canonical: publicConfig.siteUrl },
  openGraph: {
    type: "website",
    url: publicConfig.siteUrl,
    siteName: "The Settlement Gap",
    title,
    description,
    images: [{ url: `${publicConfig.siteUrl}/opengraph-image`, width: 1200, height: 630, alt: title }],
  },
  twitter: {
    card: "summary_large_image",
    title,
    description,
    images: [`${publicConfig.siteUrl}/opengraph-image`],
  },
};

export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: "#14161D",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${displayFont.variable} ${bodyFont.variable}`}>
      <body>
        <a className="skip-link" href="#main-content">Skip to the walkthrough</a>
        {children}
      </body>
    </html>
  );
}
