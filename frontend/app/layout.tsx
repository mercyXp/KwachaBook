import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";
import { OfflineProvider } from "@/lib/offline/context";
import { ServiceWorker } from "@/components/pwa";
import { themeInitScript } from "@/lib/theme";
import { LOGO_SRC } from "@/lib/logo";

export const metadata: Metadata = {
  title: "KwachaBook — Speak • Track • Grow",
  description: "AI bookkeeping on any phone. A prototype that turns daily sales into tax estimates and a path to credit for Zambia's informal traders.",
  applicationName: "KwachaBook",
  manifest: "/manifest.json",
  icons: {
    icon: [
      { url: LOGO_SRC.iconLight32, sizes: "32x32", type: "image/png", media: "(prefers-color-scheme: light)" },
      { url: LOGO_SRC.iconDark32, sizes: "32x32", type: "image/png", media: "(prefers-color-scheme: dark)" },
      { url: LOGO_SRC.iconLight, sizes: "512x512", type: "image/png", media: "(prefers-color-scheme: light)" },
      { url: LOGO_SRC.iconDark, sizes: "512x512", type: "image/png", media: "(prefers-color-scheme: dark)" },
    ],
    apple: [{ url: LOGO_SRC.apple, sizes: "180x180", type: "image/png" }],
  },
};

export const viewport: Viewport = {
  themeColor: "#C8102E",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body>
        <AuthProvider>
          <OfflineProvider>
            <ServiceWorker />
            {children}
          </OfflineProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
