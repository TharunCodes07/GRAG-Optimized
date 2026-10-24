"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { ArrowDownToLine, History } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PipelineResult } from "@/components/result-panel";
import { downloadJson } from "@/lib/api";
import type { Catalog, System } from "@/lib/types";
const Analytics = dynamic(() => import("@/components/analytics"), { loading: () => <div className="analytics-loading">Loading saved analytics…</div> });

export function SavedResearch({ catalog, animate, onAnimate }: { catalog: Catalog; animate: boolean; onAnimate: (value: boolean) => void }) {
  const [hop, setHop] = useState("3");
  const [id, setId] = useState(catalog.questions.find(item => item.hop === 3)!.id);
  const experiment = catalog.questions.find(item => item.id === id)!;
  return <div className="saved-research"><div className="saved-toolbar"><div className="saved-label"><History size={15} /> Recorded MetaQA experiments</div><Select value={hop} onValueChange={value => { setHop(value); setId(catalog.questions.find(item => item.hop === Number(value))!.id); }}><SelectTrigger aria-label="Saved results hop count"><SelectValue /></SelectTrigger><SelectContent>{[1, 2, 3].map(value => <SelectItem key={value} value={String(value)}>{value}-hop</SelectItem>)}</SelectContent></Select><Button variant="outline" size="sm" onClick={() => downloadJson(experiment, "metaqa-saved-experiment.json")}><ArrowDownToLine /> Export</Button></div>
    <Tabs defaultValue="analytics"><TabsList className="saved-tabs"><TabsTrigger value="analytics">Benchmark analytics</TabsTrigger><TabsTrigger value="evidence">Saved questions & evidence</TabsTrigger></TabsList><TabsContent value="analytics"><Analytics benchmarks={catalog.benchmarks} hop={Number(hop)} results={experiment.results} source="saved" /></TabsContent><TabsContent value="evidence"><div className="saved-question-picker"><Select value={id} onValueChange={setId}><SelectTrigger aria-label="Saved question"><SelectValue /></SelectTrigger><SelectContent>{catalog.questions.filter(item => item.hop === Number(hop)).map(item => <SelectItem key={item.id} value={item.id}>{item.question}</SelectItem>)}</SelectContent></Select></div><div className="live-comparison">{(["normal_grag", "optimized_grag"] as System[]).map(system => <PipelineResult key={`${id}-${system}`} system={system} result={experiment.results[system]} status="complete" animate={animate} onAnimate={onAnimate} />)}</div><p className="saved-provenance">{catalog.provenance}</p></TabsContent></Tabs>
  </div>;
}
