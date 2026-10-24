"use client";

import { useState } from "react";
import { Check, ChevronDown, Copy, Layers3, LoaderCircle, Network, Zap } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Markdown } from "@/components/markdown";
import { EvidenceGraph } from "@/components/network-graph";
import { cn, number } from "@/lib/utils";
import type { Result, System } from "@/lib/types";
import { systemNames } from "@/lib/types";

export function PipelineResult({ system, result, draft, status, error, animate, onAnimate, showGraph, compact = false }: {
  system: System; result?: Result; draft?: string; status?: string; error?: string;
  animate: boolean; onAnimate: (value: boolean) => void; showGraph?: (instant?: boolean) => void; compact?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const text = draft || result?.answer || "";
  const streaming = status === "generating";
  return <section className={cn("pipeline-result", compact && "compact-result", system === "optimized_grag" && "optimized-result")}>
    <div className="pipeline-result-header"><span className="assistant-avatar">{system === "optimized_grag" ? <Layers3 size={17} /> : <Network size={17} />}</span><div><strong>{systemNames[system]}{system === "optimized_grag" && <span className="pipeline-tag">CAPSULE</span>}</strong><span>{result?.model || (system === "optimized_grag" ? "Bounded capsule retrieval" : "Dense + graph retrieval")}</span></div><span className="result-state">{status === "complete" ? <Check size={12} /> : status && !["failed", "cancelled"].includes(status) ? <LoaderCircle size={12} className="spin" /> : null}{status === "generating" ? "Answering" : status === "retrieving" ? "Retrieving" : status === "indexing" ? "Preparing graph" : status === "complete" ? "Complete" : status === "failed" ? "Unavailable" : status === "cancelled" ? "Stopped" : status === "queued" ? "Waiting" : ""}</span></div>
    <div className={cn("pipeline-answer", streaming && "is-streaming")} aria-live="polite" aria-busy={streaming}>
      {text ? <Markdown>{text}</Markdown> : error ? null : <div className="answer-placeholder"><span /><span /><span /></div>}
      {error && <div className="pipeline-error">{error}</div>}
    </div>
    {result && <div className="result-measurements"><span><Zap size={11} />{number(result.retrieval_ms ?? result.latency_ms, 1)} ms <em>retrieval</em></span>{result.generation_ms != null && result.generation_ms > 0 && <span>{number(result.generation_ms / 1000, 2)} s <em>generation</em></span>}<span>{result.evidence_count} <em>facts</em></span>{result.usage?.output_tokens != null && <span>{result.usage.output_tokens} <em>tokens</em></span>}</div>}
    {(text || result) && <div className="result-actions"><Button variant="ghost" size="sm" onClick={async () => { try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1800); } catch { setCopied(false); } }}>{copied ? <Check /> : <Copy />}{copied ? "Copied" : "Copy"}</Button>{showGraph && result && <Button variant="ghost" size="sm" onClick={event => showGraph?.(event.detail === 0)}><Network /> Explore graph</Button>}{result?.first_token_ms != null && <span className="mono">first token {number(result.first_token_ms / 1000, 2)} s</span>}</div>}
    {!compact && result && <details className="result-details"><summary>Explore retrieval <ChevronDown size={13} /></summary><RetrievalDetails result={result} animate={animate} onAnimate={onAnimate} /></details>}
  </section>;
}

export function RetrievalDetails({ result, animate, onAnimate }: { result: Result; animate: boolean; onAnimate: (value: boolean) => void }) {
  return <Tabs defaultValue="graph" className="retrieval-details"><TabsList><TabsTrigger value="graph">Graph</TabsTrigger><TabsTrigger value="facts">Evidence</TabsTrigger><TabsTrigger value="context">Context</TabsTrigger><TabsTrigger value="trace">Trace</TabsTrigger></TabsList>
    <TabsContent value="graph"><EvidenceGraph graph={result.graph} animate={animate} onAnimate={onAnimate} /></TabsContent>
    <TabsContent value="facts"><div className="facts-list">{result.evidence.map((fact, index) => <div key={`${fact.id}-${index}`}><span className="fact-rank mono">{String(index + 1).padStart(2, "0")}</span><p>{fact.text}<code>{fact.id}</code></p></div>)}</div></TabsContent>
    <TabsContent value="context"><pre className="raw-context">{result.context || "No context retrieved."}</pre></TabsContent>
    <TabsContent value="trace"><pre className="raw-context">{JSON.stringify({ provider: result.provider, model: result.model, retrieval_ms: result.retrieval_ms, generation_ms: result.generation_ms, first_token_ms: result.first_token_ms, usage: result.usage, stages_ms: result.stage_ms, details: result.details, source_file: result.source_file, protocol: result.protocol, index_seconds: result.index_seconds }, null, 2)}</pre></TabsContent>
  </Tabs>;
}
