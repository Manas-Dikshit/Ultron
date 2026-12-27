import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ultron — Brain Signal Intelligence",
  description: "Computational neuroscience and EEG signal analysis platform.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
