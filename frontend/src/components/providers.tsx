"use client";
import { ThemeProvider } from "next-themes";
import { MotionConfig } from "motion/react";
import { TooltipProvider } from "@/components/ui/tooltip";

export function Providers({ children }: { children: React.ReactNode }) {
  return <ThemeProvider attribute="class" defaultTheme="dark" enableSystem><MotionConfig reducedMotion="user"><TooltipProvider delayDuration={250}>{children}</TooltipProvider></MotionConfig></ThemeProvider>;
}
