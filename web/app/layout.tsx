import type { Metadata } from "next";
import { Inter, Newsreader } from "next/font/google";
import "./globals.css";

export const metadata: Metadata = {
  title: "Undercut: stewards' decision precedents",
  description:
    "Ask about an incident and get similar stewards' decisions, the penalties given and whether they were consistent, cited to FIA documents.",
};

const sans = Inter({ subsets: ["latin"], variable: "--font-sans" });
const serif = Newsreader({ subsets: ["latin"], variable: "--font-serif" });

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${sans.variable} ${serif.variable}`}>
      <body>{children}</body>
    </html>
  );
}
