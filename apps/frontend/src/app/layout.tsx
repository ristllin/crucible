import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";
import { AppNav } from "@/components/app-nav";
import { Toaster } from "sonner";

export const metadata: Metadata = {
  title: "Crucible",
  description: "Adversarial Security Hardening Framework",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <div className="flex h-screen">
            <AppNav />
            <main className="flex-1 overflow-auto">{children}</main>
          </div>
          <Toaster position="top-right" richColors />
        </Providers>
      </body>
    </html>
  );
}
