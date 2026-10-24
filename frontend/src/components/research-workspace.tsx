"use client";

import dynamic from "next/dynamic";
import { ArrowDownToLine } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SavedResearch } from "@/components/saved-research";
import { useStudioView } from "@/components/studio-view-context";
import { downloadJson } from "@/lib/api";
const Analytics = dynamic(() => import("@/components/analytics"), { loading: () => <div className="analytics-loading">Loading analytics…</div> });

export function ResearchWorkspace() {
  const { conversation, researchSource, researchTab, latestResearch, catalog, animate, setAnimate } = useStudioView();
  if (researchSource === "saved") return <div className="research-route-scroll"><SavedResearch catalog={catalog} animate={animate} onAnimate={setAnimate} /></div>;
  if (researchTab === "analytics" && latestResearch?.job) return <div className="research-route-scroll"><div className="live-analytics-wrapper"><div className="live-analytics-question"><span className="eyebrow">LATEST QUESTION</span><p>{latestResearch.question}</p><Button variant="outline" size="sm" onClick={() => downloadJson(latestResearch.job, "metaqa-live-comparison.json")}><ArrowDownToLine /> Export run</Button></div><Analytics benchmarks={catalog.benchmarks} hop={3} results={latestResearch.job.results} source="live" /></div></div>;
  return <section className="research-route-chat" aria-label="Live research comparison">{conversation}</section>;
}
