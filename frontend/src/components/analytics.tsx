"use client";

import { useMemo } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowDownRight, ArrowUpRight, Clock3, Database, FileText, Info } from "lucide-react";
import { number } from "@/lib/utils";
import type { Benchmark, Result, System } from "@/lib/types";

const colors = { normal_grag: "var(--chart-baseline)", optimized_grag: "var(--chart-optimized)" };
const tooltipStyle = { background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 10, color: "var(--foreground)", fontSize: 12 };
const tick = { fill: "var(--muted-foreground)", fontSize: 11, fontFamily: "Geist Mono Variable, monospace" };
const stageLabels: Record<string, string> = { embed_query: "Embedding", dense_candidate_search: "Dense search", rank_vector_evidence: "Vector ranking", extract_query_entities: "Entities", graph_expand: "Expansion", rank_graph_evidence: "Graph ranking", build_context: "Context", route_capsules: "Routing", bounded_path_search: "Path search", generate_answer: "LLM generation" };

export default function Analytics({ benchmarks, hop, results, source }: { benchmarks: Benchmark[]; hop: number; results: Partial<Record<System, Result>>; source: string }) {
  const selected = benchmarks.filter(row => row.hop === hop);
  const baseline = selected.find(row => row.system === "normal_grag");
  const optimized = selected.find(row => row.system === "optimized_grag");
  const isLive = source === "live";
  const baseMs = isLive ? results.normal_grag?.retrieval_ms ?? results.normal_grag?.latency_ms : baseline?.mean_ms;
  const optMs = isLive ? results.optimized_grag?.retrieval_ms ?? results.optimized_grag?.latency_ms : optimized?.mean_ms;
  const speedup = baseMs && optMs ? baseMs / optMs : null;
  const paired = hop !== 1 || isLive;
  const latencyData = [
    { name: "Mean", normal_grag: baseline?.mean_ms, optimized_grag: optimized?.mean_ms },
    { name: "Median", normal_grag: baseline?.p50_ms, optimized_grag: optimized?.p50_ms },
    { name: "P95", normal_grag: baseline?.p95_ms, optimized_grag: optimized?.p95_ms },
  ];
  const liveLatencyData = [
    { name: "Retrieval", normal_grag: baseMs, optimized_grag: optMs },
    { name: "Generation", normal_grag: results.normal_grag?.generation_ms, optimized_grag: results.optimized_grag?.generation_ms },
  ];
  const stageData = useMemo(() => {
    const normal = isLive ? results.normal_grag?.stage_ms : baseline?.stage_ms;
    const opt = isLive ? results.optimized_grag?.stage_ms : optimized?.stage_ms;
    const stages = new Set([...Object.keys(normal || {}), ...Object.keys(opt || {})]);
    return [...stages].map(stage => ({ name: stageLabels[stage] || stage.replaceAll("_", " "), normal_grag: normal?.[stage] || 0, optimized_grag: opt?.[stage] || 0 })).filter(row => row.normal_grag + row.optimized_grag >= .015).sort((a, b) => b.normal_grag + b.optimized_grag - a.normal_grag - a.optimized_grag).slice(0, 8);
  }, [baseline, optimized, results, isLive]);
  const distribution = useMemo(() => {
    const ordered = (row?: Benchmark) => [...(row?.latencies || [])].sort((a, b) => a - b);
    const normal = ordered(baseline), opt = ordered(optimized);
    return Array.from({ length: 21 }, (_, i) => ({ percentile: i * 5, normal_grag: normal[Math.min(normal.length - 1, Math.floor(i / 20 * normal.length))], optimized_grag: opt[Math.min(opt.length - 1, Math.floor(i / 20 * opt.length))] }));
  }, [baseline, optimized]);
  const normalChars = isLive ? results.normal_grag?.context_chars : baseline?.context_chars;
  const optChars = isLive ? results.optimized_grag?.context_chars : optimized?.context_chars;
  const reduction = normalChars && optChars ? (1 - optChars / normalChars) * 100 : null;
  const sampleCount = baseline?.queries;

  return <div className="analytics">
    <div className="analytics-heading"><div><span className="eyebrow">{isLive ? "CURRENT RUN" : "RECORDED BENCHMARK"}</span><h2>{isLive ? "Your comparison, measured." : "Less search. More signal."}</h2></div><span className="data-label"><span className="status-dot" /> {isLive ? "Live wall-clock measurements" : `${number(sampleCount, 0)} baseline · ${number(optimized?.queries, 0)} optimized queries`}</span></div>
    {!paired && <div className="notice"><Info size={15} /><span>1-hop series come from separate experiments with different sample counts. They are shown for inspection; speedup is not attributed to a controlled paired comparison.</span></div>}
    <div className="stat-row">
      <Metric label={isLive ? "OPTIMIZED LATENCY" : "MEAN RETRIEVAL"} value={number(optMs, 2)} unit="ms" icon={<Clock3 size={16} />} caption={isLive ? "Current query · index build excluded" : `P95 ${number(optimized?.p95_ms, 2)} ms`} />
      <Metric label="RETRIEVAL SPEEDUP" value={paired ? number(speedup, 1) : "—"} unit={paired && speedup ? "×" : ""} icon={<ArrowUpRight size={16} />} caption={paired ? (baseMs ? `GraphRAG ${number(baseMs, 2)} ms` : "Waiting for both systems") : "Independent experiments"} />
      <Metric label="CONTEXT REDUCTION" value={reduction == null ? "—" : number(Math.abs(reduction), 1)} unit={reduction == null ? "" : "%"} icon={<FileText size={16} />} caption={reduction != null && reduction < 0 ? "Larger optimized context" : `${number(optChars, 0)} vs ${number(normalChars, 0)} characters`} />
      <Metric label={isLive ? "LOCAL CPU TIME" : "CONTEXT ANSWER RECALL"} value={isLive ? number(results.optimized_grag?.cpu_ms, 2) : number(optimized?.context_recall == null ? null : optimized.context_recall * 100, 1)} unit={isLive ? "ms" : "%"} icon={<Database size={16} />} caption={isLive ? "API process · model server excluded" : "Answer-set recall in retrieved context"} />
    </div>
    <div className="chart-grid">
      <section className="chart-panel"><div className="chart-heading"><div><h3>Latency comparison</h3><p>{isLive ? "Retrieval and LLM generation for the current question" : "Retrieval wall time · lower is better"}</p></div><span className="mono">ms</span></div><div className="chart-legend"><span><i style={{ background: colors.normal_grag }} /> GraphRAG</span><span><i style={{ background: colors.optimized_grag }} /> Optimized</span></div><div className="chart-body"><ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={1}><BarChart data={isLive ? liveLatencyData : latencyData} barGap={7} margin={{ top: 14, right: 4, bottom: 0, left: -20 }}><CartesianGrid stroke="var(--border)" vertical={false} strokeDasharray="3 4" /><XAxis dataKey="name" tick={tick} axisLine={false} tickLine={false} dy={8} /><YAxis tick={tick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--muted)", opacity: .5 }} formatter={(value, name) => [`${number(Number(value), 2)} ms`, name === "normal_grag" ? "GraphRAG" : "Optimized"]} /><Bar dataKey="normal_grag" fill={colors.normal_grag} maxBarSize={44} radius={[4, 4, 0, 0]} isAnimationActive={false} /><Bar dataKey="optimized_grag" fill={colors.optimized_grag} maxBarSize={44} radius={[4, 4, 0, 0]} isAnimationActive={false} /></BarChart></ResponsiveContainer></div></section>
      <section className="chart-panel"><div className="chart-heading"><div><h3>Where the time goes</h3><p>{isLive ? "Per-stage timing for this query" : "Mean recorded time by retrieval stage"}</p></div><span className="mono">ms</span></div><div className="chart-body stages-chart"><ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={1}><BarChart layout="vertical" data={stageData} barGap={2} margin={{ top: 5, bottom: 0, right: 12, left: 0 }}><CartesianGrid stroke="var(--border)" horizontal={false} strokeDasharray="3 4" /><XAxis type="number" tick={tick} axisLine={false} tickLine={false} /><YAxis type="category" dataKey="name" tick={{ ...tick, fontFamily: "inherit" }} width={100} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--muted)", opacity: .5 }} formatter={(value, name) => [`${number(Number(value), 3)} ms`, name === "normal_grag" ? "GraphRAG" : "Optimized"]} /><Bar dataKey="normal_grag" fill={colors.normal_grag} radius={[0, 3, 3, 0]} isAnimationActive={false} /><Bar dataKey="optimized_grag" fill={colors.optimized_grag} radius={[0, 3, 3, 0]} isAnimationActive={false} /></BarChart></ResponsiveContainer></div></section>
      {!isLive && <section className="chart-panel"><div className="chart-heading"><div><h3>Latency across percentiles</h3><p>Distribution of recorded queries · not a time series</p></div><span className="mono">ms</span></div><div className="chart-body"><ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={1}><AreaChart data={distribution} margin={{ top: 25, right: 8, bottom: 0, left: -15 }}><defs><linearGradient id="latency-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={colors.normal_grag} stopOpacity={.22} /><stop offset="1" stopColor={colors.normal_grag} stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="var(--border)" vertical={false} strokeDasharray="3 4" /><XAxis dataKey="percentile" tick={tick} axisLine={false} tickLine={false} tickFormatter={value => `P${value}`} minTickGap={28} /><YAxis tick={tick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} labelFormatter={label => `Percentile ${label}`} formatter={(value, name) => [`${number(Number(value), 2)} ms`, name === "normal_grag" ? "GraphRAG" : "Optimized"]} /><Area type="monotone" dataKey="normal_grag" stroke={colors.normal_grag} fill="url(#latency-fill)" strokeWidth={2} isAnimationActive={false} /><Area type="monotone" dataKey="optimized_grag" stroke={colors.optimized_grag} fill="transparent" strokeWidth={2.5} isAnimationActive={false} /></AreaChart></ResponsiveContainer></div></section>}
      <section className="chart-panel compute-panel"><div className="chart-heading"><div><h3>Compute footprint</h3><p>{isLive ? "Observed counters for the current run" : "Recorded retrieval volume and query operations"}</p></div><ArrowDownRight size={18} /></div><table className="compute-table"><thead><tr><th>Metric</th><th>GraphRAG</th><th>Optimized</th></tr></thead><tbody>
        <tr><td>Evidence units</td><td>{number(isLive ? results.normal_grag?.evidence_count : baseline?.evidence_count, 1)}</td><td>{number(isLive ? results.optimized_grag?.evidence_count : optimized?.evidence_count, 1)}</td></tr>
        <tr><td>Context characters</td><td>{number(normalChars, 0)}</td><td>{number(optChars, 0)}</td></tr>
        <tr><td>Query embedding calls</td><td>{isLive ? number(results.normal_grag?.embedding_calls, 0) : "1"}</td><td>{isLive ? number(results.optimized_grag?.embedding_calls, 0) : "0"}</td></tr>
        <tr><td>Local CPU time</td><td>{isLive ? `${number(results.normal_grag?.cpu_ms, 2)} ms` : "Not recorded"}</td><td>{isLive ? `${number(results.optimized_grag?.cpu_ms, 2)} ms` : "Not recorded"}</td></tr>
      </tbody></table><p className="compute-note"><Info size={13} /> Memory, energy, GPU time and FLOPs were not recorded. Operation counts are not FLOP estimates.</p></section>
    </div>
    <div className="protocol-note"><Info size={14} /><p>{isLive ? "Live timing excludes offline index construction. CPU time covers this API process; external model inference is excluded. Single-query results are not a benchmark. Generation uses the same configured LLM for both systems when enabled." : `Saved ${hop}-hop vanilla test results. Uncached query embedding is included; offline indexing and answer generation are excluded. Optimized retrieval uses a trained relation planner with symbolic execution; this is not a same-generator ablation.`}</p></div>
  </div>;
}

function Metric({ label, value, unit, icon, caption }: { label: string; value: string; unit: string; icon: React.ReactNode; caption: string }) {
  return <div className="metric"><div className="metric-label">{label}{icon}</div><div className="metric-value">{value}<span>{unit}</span></div><p>{caption}</p></div>;
}
