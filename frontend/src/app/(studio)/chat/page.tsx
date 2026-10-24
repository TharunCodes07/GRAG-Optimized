import type { Metadata } from "next";
import { ChatWorkspace } from "@/components/chat-workspace";

export const metadata: Metadata = { title: "Chat — Capsule" };
export default function ChatPage() { return <ChatWorkspace />; }
