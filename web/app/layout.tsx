import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Undercut: stewards' decision precedents",
  description:
    "Ask about an incident and get similar stewards' decisions, the penalties given and whether they were consistent, cited to FIA documents.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
