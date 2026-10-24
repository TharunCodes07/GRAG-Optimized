"use client";

import Link from "next/link";
import { ChartNoAxesCombined, FlaskConical, History, Layers3, MessageSquare, Moon, PanelLeftClose, Plus, Radio, Settings2, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader, SidebarMenu, SidebarMenuButton, SidebarMenuItem, SidebarSeparator, SidebarTrigger, useSidebar } from "@/components/ui/sidebar";
import { cn } from "@/lib/utils";
import type { Mode } from "@/lib/types";

type AppSidebarProps = {
  mode: Mode;
  busy: boolean;
  connected: boolean;
  providerName: string;
  theme: string;
  onSettings: () => void;
  onTheme: () => void;
  onNewChat: () => void;
  researchSource: string;
  researchTab: string;
  onResearchView: (source: string, tab?: string) => void;
  hasResearchResults: boolean;
};

export function AppSidebar({ mode, busy, connected, providerName, theme, onSettings, onTheme, onNewChat, researchSource, researchTab, onResearchView, hasResearchResults }: AppSidebarProps) {
  const { isMobile, setOpenMobile, toggleSidebar } = useSidebar();
  const closeMobile = () => { if (isMobile) setOpenMobile(false); };
  return <Sidebar collapsible="offcanvas" className="studio-sidebar" aria-label="Studio navigation">
    <SidebarHeader className="studio-sidebar-header">
      <Link href="/chat" className="brand sidebar-brand" onClick={closeMobile} aria-label="Capsule chat"><span className="brand-mark"><Layers3 size={23} strokeWidth={1.6} /></span><span>capsule<span className="brand-dot">.</span></span></Link>
      <Button variant="ghost" size="icon" aria-label="Close sidebar" className="sidebar-close" onClick={toggleSidebar}><PanelLeftClose /></Button>
    </SidebarHeader>
    <SidebarContent>
      <SidebarGroup className="sidebar-start-group"><SidebarGroupContent><SidebarMenu><SidebarMenuItem><SidebarMenuButton className="sidebar-new-chat" disabled={busy} onClick={() => { onNewChat(); closeMobile(); }}><Plus /><span>New {mode === "demo" ? "chat" : "comparison"}</span></SidebarMenuButton></SidebarMenuItem></SidebarMenu></SidebarGroupContent></SidebarGroup>
      <SidebarGroup><SidebarGroupLabel>Workspace</SidebarGroupLabel><SidebarGroupContent><SidebarMenu>
        <SidebarMenuItem><SidebarMenuButton asChild isActive={mode === "demo"}><Link href="/chat" aria-current={mode === "demo" ? "page" : undefined} onClick={closeMobile}><MessageSquare /><span>Chat</span></Link></SidebarMenuButton></SidebarMenuItem>
        <SidebarMenuItem><SidebarMenuButton asChild isActive={mode === "research"}><Link href="/research" aria-current={mode === "research" ? "page" : undefined} onClick={closeMobile}><FlaskConical /><span>Research</span></Link></SidebarMenuButton></SidebarMenuItem>
      </SidebarMenu></SidebarGroupContent></SidebarGroup>
      {mode === "research" && <SidebarGroup><SidebarGroupLabel>Research views</SidebarGroupLabel><SidebarGroupContent><SidebarMenu>
        <SidebarMenuItem><SidebarMenuButton isActive={researchSource === "live" && researchTab === "compare"} onClick={() => { onResearchView("live", "compare"); closeMobile(); }}><Radio /><span>Live comparison</span></SidebarMenuButton></SidebarMenuItem>
        <SidebarMenuItem><SidebarMenuButton disabled={!hasResearchResults} isActive={researchSource === "live" && researchTab === "analytics"} onClick={() => { onResearchView("live", "analytics"); closeMobile(); }}><ChartNoAxesCombined /><span>Current run analytics</span></SidebarMenuButton></SidebarMenuItem>
        <SidebarMenuItem><SidebarMenuButton isActive={researchSource === "saved"} onClick={() => { onResearchView("saved"); closeMobile(); }}><History /><span>Saved results</span></SidebarMenuButton></SidebarMenuItem>
      </SidebarMenu></SidebarGroupContent></SidebarGroup>}
      <div className="sidebar-dataset-note"><span className="tiny-square" /><span>MetaQA movie graph</span><span className="mono">01—03 HOP</span></div>
    </SidebarContent>
    <SidebarFooter className="studio-sidebar-footer"><SidebarSeparator /><SidebarMenu>
      <SidebarMenuItem><SidebarMenuButton onClick={() => { onSettings(); closeMobile(); }}><Settings2 /><span>Models & settings</span></SidebarMenuButton></SidebarMenuItem>
      <SidebarMenuItem><SidebarMenuButton onClick={onTheme}>{theme === "light" ? <Moon /> : <Sun />}<span>{theme === "light" ? "Dark theme" : "Light theme"}</span><span className="sidebar-theme-label">{theme === "light" ? "Light" : "Dark"}</span></SidebarMenuButton></SidebarMenuItem>
    </SidebarMenu><button className="sidebar-connection" onClick={() => { onSettings(); closeMobile(); }}><span className={cn("status-dot", !connected && "offline")} /><span>{connected ? `${providerName} connected` : "Connect a model"}</span><span className="mono">LOCAL API</span></button></SidebarFooter>
  </Sidebar>;
}

export function FloatingSidebarTrigger() {
  const { open, isMobile } = useSidebar();
  if (open && !isMobile) return null;
  return <SidebarTrigger className="floating-sidebar-trigger" aria-label="Open sidebar" />;
}
