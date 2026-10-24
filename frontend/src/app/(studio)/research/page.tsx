import type { Metadata } from "next";
import { ResearchWorkspace } from "@/components/research-workspace";

export const metadata: Metadata = { title: "Research — Capsule" };
export default function ResearchPage() { return <ResearchWorkspace />; }
