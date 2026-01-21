import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Master MCP - Intelligent Multi-MCP Orchestration",
  description: "A central MCP server that connects to multiple MCP servers and intelligently routes user queries to the appropriate tools, with AI-powered or rule-based routing.",
  keywords: ["MCP", "Model Context Protocol", "AI", "orchestration", "routing", "automation", "developer tools"],
  authors: [{ name: "Master MCP Team" }],
  openGraph: {
    title: "Master MCP - Intelligent Multi-MCP Orchestration",
    description: "Connect to multiple MCP servers and intelligently route queries with AI-powered routing.",
    type: "website",
    locale: "en_US",
  },
  twitter: {
    card: "summary_large_image",
    title: "Master MCP - Intelligent Multi-MCP Orchestration",
    description: "Connect to multiple MCP servers and intelligently route queries with AI-powered routing.",
  },
  robots: "index, follow",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased">
        {children}
      </body>
    </html>
  );
}
