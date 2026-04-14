import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { ClerkProvider } from '@clerk/nextjs'
import { PostHogProvider } from '@/lib/posthog'
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "PetMind AI - 免费宠物粮成分检测 | AI 识别风险成分",
  description: "依托 FDA、RASFF 等全球权威数据库，AI 实时审计宠物粮成分安全性。上传成分表照片，秒出专业安全报告。",
  keywords: ["宠物粮", "成分检测", "宠物安全", "AI审计", "FDA", "宠物食品", "猫粮", "狗粮"],
  authors: [{ name: "PetMind AI" }],
  openGraph: {
    type: "website",
    locale: "zh_CN",
    url: "https://petmind.vip",
    siteName: "PetMind AI",
    title: "PetMind AI - 免费宠物粮成分检测 | AI 识别风险成分",
    description: "别让你的爱变成伤害。AI 实时审计，揭开宠物粮成分真相。已收录 163+ 条全球风险记录。",
    images: [
      {
        url: "https://petmind.vip/og.png",
        width: 1200,
        height: 630,
        alt: "PetMind AI - 宠物粮成分安全审计",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "PetMind AI - 免费宠物粮成分检测",
    description: "AI 实时审计宠物粮成分安全性，已收录 163+ 条全球风险记录。",
    images: ["https://petmind.vip/og.png"],
  },
  robots: {
    index: true,
    follow: true,
  },
  icons: {
    icon: "/favicon.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="zh-CN"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-white text-[#1A1A2E]">
        <ClerkProvider>
          <PostHogProvider>
            {children}
          </PostHogProvider>
        </ClerkProvider>
      </body>
    </html>
  );
}
