import { ChatStudio } from "@/components/chat-studio";
import replay from "@/data/studio.json";
import type { Catalog } from "@/lib/types";

export default function StudioLayout({ children }: { children: React.ReactNode }) {
  return <ChatStudio catalog={replay as unknown as Catalog}>{children}</ChatStudio>;
}
