"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { ArrowRight, ArrowUp, ChevronDown, Info, Layers3, LoaderCircle, Network, Radio, RefreshCw, Square, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tip } from "@/components/ui/tooltip";
import { PipelineResult } from "@/components/result-panel";
import { AppSidebar, FloatingSidebarTrigger } from "@/components/app-sidebar";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { StudioViewContext } from "@/components/studio-view-context";
import { api } from "@/lib/api";
import { cn, number } from "@/lib/utils";
import type { Catalog, ChatTurn, Job, Mode, Provider, ProviderInfo, System } from "@/lib/types";
const providerNames = { ollama: "Ollama", groq: "Groq", gemini: "Gemini" };

export function ChatStudio({ catalog, children }: { catalog: Catalog; children: React.ReactNode }) {
  const pathname = usePathname();
  const mode: Mode = pathname.startsWith("/research") ? "research" : "demo";
  const [researchSource, setResearchSource] = useState("live");
  const [researchTab, setResearchTab] = useState("compare");
  const [provider, setProvider] = useState<Provider>("ollama");
  const [models, setModels] = useState<Partial<Record<Provider, string>>>({});
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [keys, setKeys] = useState<Partial<Record<Provider, string>>>({});
  const [connections, setConnections] = useState(false);
  const [connectionProvider, setConnectionProvider] = useState<Provider>("ollama");
  const [discovering, setDiscovering] = useState(false);
  const [connectionError, setConnectionError] = useState("");
  const [backend, setBackend] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [animate, setAnimate] = useState(true);
  const [scope, setScope] = useState("capsules_with_portals");
  const [activeGraphId, setActiveGraphId] = useState<string | null>(null);
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [evidenceSelection, setEvidenceSelection] = useState(0);
  const [instantSelection, setInstantSelection] = useState(false);
  const [graphTab, setGraphTab] = useState("network");
  const [mounted, setMounted] = useState(false);
  const [error, setError] = useState("");
  const scroll = useRef<HTMLDivElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const followScroll = useRef(true);
  const lifecycle = useRef(0);
  const autoOpenedEvidence = useRef(new Set<string>());
  const { resolvedTheme, setTheme } = useTheme();
  const info = providers.find(item => item.id === provider);
  const model = models[provider] || info?.default_model || (provider === "ollama" ? "qwen3:4b-instruct" : "");
  const visible = turns.filter(turn => turn.mode === mode);
  const latest = visible.at(-1);
  const activeRun = turns.findLast(turn => turn.status === "pending");
  const graphTurn = visible.find(turn => turn.id === activeGraphId) || latest;
  const graphResult = graphTurn?.job?.results.optimized_grag;
  const connectionInfo = providers.find(item => item.id === connectionProvider);
  const latestResearch = turns.filter(turn => turn.mode === "research" && turn.job).at(-1);
  const graphHasEvidence = Boolean(graphResult && (graphResult.graph.nodes.length || graphResult.evidence_count));

  useEffect(() => {
    if (mode !== "demo" || !graphTurn?.id || !graphHasEvidence || autoOpenedEvidence.current.has(graphTurn.id)) return;
    autoOpenedEvidence.current.add(graphTurn.id);
    setInstantSelection(false);
    setEvidenceOpen(true);
  }, [mode, graphTurn?.id, graphHasEvidence]);

  const receiveProvider = useCallback((item: ProviderInfo) => {
    setProviders(previous => [...previous.filter(row => row.id !== item.id), item]);
    if (item.models.length) setModels(previous => {
      if (previous[item.id] && item.models.some(row => row.id === previous[item.id])) return previous;
      return { ...previous, [item.id]: item.models.some(row => row.id === item.default_model) ? item.default_model : item.models[0].id };
    });
  }, []);

  useEffect(() => {
    setMounted(true);
    const controller = new AbortController();
    api<{ providers: ProviderInfo[] }>("/providers", { signal: controller.signal }).then(data => { data.providers.forEach(receiveProvider); setBackend(true); }).catch(() => setBackend(false));
    return () => { controller.abort(); lifecycle.current++; };
  }, [receiveProvider]);
  useEffect(() => { if (scroll.current && followScroll.current) scroll.current.scrollTop = scroll.current.scrollHeight; }, [turns, mode]);

  function selectQuestion(id: string, instant = false) {
    const selected = turns.find(turn => turn.id === id);
    setActiveGraphId(id);
    setGraphTab("network");
    setInstantSelection(instant);
    setEvidenceSelection(value => value + 1);
    setEvidenceOpen(Boolean(selected?.job?.results.optimized_grag));
    if (selected?.job?.results.optimized_grag) autoOpenedEvidence.current.add(id);
  }

  function updateTurn(id: string, values: Partial<ChatTurn>) { setTurns(previous => previous.map(turn => turn.id === id ? { ...turn, ...values } : turn)); }
  async function refreshProvider() {
    setDiscovering(true); setConnectionError("");
    try {
      const item = await api<ProviderInfo>(`/providers/${connectionProvider}/models`, { method: "POST", body: JSON.stringify({ api_key: keys[connectionProvider] || undefined }) });
      receiveProvider(item); setBackend(true);
      if (item.available) setProvider(connectionProvider);
    } catch (exception) { setConnectionError(exception instanceof Error ? exception.message : "Connection failed"); }
    finally { setDiscovering(false); }
  }

  async function send() {
    const text = question.trim();
    if (busy || text.length < 3) return;
    if (!model) { setConnectionProvider(provider); setConnections(true); setError("Connect this provider and choose a model before sending."); return; }
    const localId = crypto.randomUUID();
    const generation = lifecycle.current;
    const history = visible.filter(turn => turn.status === "complete" && turn.job?.results.optimized_grag?.answer).slice(-5).flatMap(turn => [
      { role: "user", content: turn.question.slice(0, 1800) },
      { role: "assistant", content: turn.job!.results.optimized_grag!.answer.slice(0, 2500) },
    ]);
    const turn: ChatTurn = { id: localId, question: text, mode, provider, model, job: null, status: "pending" };
    setTurns(previous => [...previous, turn]);
    if (mode === "demo") { setActiveGraphId(localId); setEvidenceOpen(false); }
    setQuestion(""); setError(""); setBusy(true); followScroll.current = true;
    try {
      let job = await api<Job>("/runs", { method: "POST", body: JSON.stringify({ question: text, mode, provider, model, generate: true, scope, history, api_key: keys[provider] || undefined }) });
      setBackend(true); updateTurn(localId, { job });
      while (["queued", "running"].includes(job.status)) {
        await new Promise(resolve => setTimeout(resolve, 450));
        if (generation !== lifecycle.current) return;
        job = await api<Job>(`/runs/${job.id}`);
        if (generation !== lifecycle.current) return;
        updateTurn(localId, { job });
      }
      updateTurn(localId, { job, status: job.status === "cancelled" ? "cancelled" : job.status === "failed" ? "failed" : "complete" });
    } catch (exception) { updateTurn(localId, { status: "failed", error: exception instanceof Error ? exception.message : "The message could not be sent." }); }
    finally { if (generation === lifecycle.current) setBusy(false); }
  }

  async function stop() {
    if (!activeRun?.job) return;
    try { const job = await api<Job>(`/runs/${activeRun.job.id}`, { method: "DELETE" }); updateTurn(activeRun.id, { job, status: "cancelled" }); }
    catch (exception) { setError(exception instanceof Error ? exception.message : "Could not stop the run."); }
  }

  const composer = <div className="composer-area"><form className="chat-composer query-beam" onSubmit={event => { event.preventDefault(); void send(); }}><div className="composer-inner"><textarea ref={textarea} aria-label={mode === "demo" ? "Chat message" : "Research question"} placeholder={mode === "demo" ? "Ask about a movie, actor, or a connection…" : "Ask one question. Compare both pipelines…"} value={question} onChange={event => setQuestion(event.target.value)} maxLength={1200} rows={2} onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send(); } }} />
    <div className="composer-toolbar"><div className="composer-models"><Select value={provider} onValueChange={value => setProvider(value as Provider)} disabled={busy}><SelectTrigger aria-label="LLM provider" className="provider-select"><span className={cn("provider-dot", info?.available && "connected")} /><SelectValue /></SelectTrigger><SelectContent>{Object.entries(providerNames).map(([id, name]) => <SelectItem value={id} key={id}>{name}</SelectItem>)}</SelectContent></Select><Select value={model || "__empty"} onValueChange={value => setModels(previous => ({ ...previous, [provider]: value }))} disabled={busy || !model && !info?.models.length}><SelectTrigger aria-label="Chat model" className="model-select"><SelectValue /></SelectTrigger><SelectContent>{info?.models.length ? info.models.map(item => <SelectItem key={item.id} value={item.id}>{item.id}</SelectItem>) : <SelectItem value={model || "__empty"}>{model || "Connect a model"}</SelectItem>}</SelectContent></Select></div><Tip label={busy ? "Stop response" : "Send message · Enter"}><Button type={busy ? "button" : "submit"} size="icon" className="send-button" aria-label={busy ? "Stop response" : "Send message"} disabled={busy ? !activeRun?.job : question.trim().length < 3 || !model} onClick={busy ? stop : undefined}>{busy ? <Square size={13} fill="currentColor" /> : <ArrowUp size={19} />}</Button></Tip></div></div></form><div className="composer-footnote"><span><span className="status-dot" /> {mode === "demo" ? "Optimized GraphRAG" : "Same model · two retrieval pipelines"}</span><span>MetaQA · Shift + Enter for a new line</span></div></div>;

  const conversation = <div className={cn("chat-column", mode === "research" && "research-chat-column")}><div ref={scroll} className="chat-scroll" onScroll={event => { const element = event.currentTarget; followScroll.current = element.scrollHeight - element.scrollTop - element.clientHeight < 120; }}>
    {visible.length === 0 ? <div className="chat-welcome"><span className="welcome-symbol"><Layers3 size={31} strokeWidth={1.2} /></span><span className="eyebrow">METAQA / {mode === "demo" ? "CHAT" : "LIVE RESEARCH"}</span><h1>{mode === "demo" ? <>Every answer has<br /><span>a connection.</span></> : <>One question.<br /><span>Two perspectives.</span></>}</h1><p>{mode === "demo" ? "Chat with the movie knowledge graph. Follow the evidence behind every answer." : "Send a question to GraphRAG and optimized GraphRAG. Compare their LLM answers, evidence, and compute side by side."}</p><div className="starter-questions">{["Who directed [Titanic]?", "What genres are the movies directed by [Christopher Nolan]?", "Who acted in the movies directed by the director of [Lone Survivor]?"].map(item => <button key={item} onClick={() => { setQuestion(item); textarea.current?.focus(); }}>{item}<ArrowUp size={13} /></button>)}</div>{!info?.available && <button className="connect-prompt" onClick={() => { setConnectionProvider(provider); setConnections(true); }}><Radio size={13} /> Connect {providerNames[provider]} to start chatting <ArrowRight size={12} /></button>}</div> : <div className="chat-transcript">{visible.map(turn => <article className="chat-turn" key={turn.id}><div className="user-message"><span className="user-avatar">You</span>{turn.mode === "demo" ? <button type="button" className="question-select" disabled={!turn.job?.results.optimized_grag} onClick={event => selectQuestion(turn.id, event.detail === 0)} aria-label={`Show evidence for: ${turn.question}`} aria-pressed={evidenceOpen && graphTurn?.id === turn.id} aria-controls={evidenceOpen ? "question-evidence-panel" : undefined}><span>{turn.question}</span><Network size={14} className="question-evidence-icon" /></button> : <p>{turn.question}</p>}</div>
      {turn.job?.retrieval_question && turn.job.retrieval_question !== turn.question && <details className="rewritten-question"><summary>Resolved question <ChevronDown size={11} /></summary><p>{turn.job.retrieval_question}</p></details>}
      <div className={cn(turn.mode === "research" && "live-comparison")}>{(turn.mode === "research" ? ["normal_grag", "optimized_grag"] : ["optimized_grag"]).map(value => {
        const system = value as System;
        return <PipelineResult key={system} system={system} result={turn.job?.results[system]} draft={turn.job?.drafts?.[system]} status={turn.status === "cancelled" ? "cancelled" : turn.job?.system_status?.[system] || (turn.status === "failed" ? "failed" : turn.status === "complete" ? "complete" : "queued")} error={turn.error || turn.job?.errors[system] || (turn.job?.errors as Record<string, string> | undefined)?.model} animate={animate} onAnimate={setAnimate} compact={turn.mode === "demo"} showGraph={turn.mode === "demo" ? (instant) => selectQuestion(turn.id, instant) : undefined} />;
      })}</div>{turn.status === "pending" && <div className="chat-job-status" role="status"><LoaderCircle size={12} className="spin" /> {turn.job?.phase || "Connecting to the local API…"}</div>}{turn.job && turn.job.preparation_ms > 0 && <span className="preparation-time mono">Shared query preparation: {number(turn.job.preparation_ms, 1)} ms</span>}</article>)}</div>}
  </div>{composer}</div>;

  const startNewChat = () => {
    setTurns(previous => previous.filter(turn => turn.mode !== mode));
    if (mode === "demo") { setActiveGraphId(null); setEvidenceOpen(false); }
    setError("");
    textarea.current?.focus();
  };
  const workspace = { mode, busy, catalog, conversation, researchSource, setResearchSource, researchTab, setResearchTab,
    latestResearch, graphTurn, graphResult, graphTab, setGraphTab, animate, setAnimate, evidenceOpen, setEvidenceOpen,
    evidenceSelection, instantSelection };

  return <StudioViewContext.Provider value={workspace}><SidebarProvider className={cn("studio", "chat-studio", "studio-shell", !animate && "motion-paused")}>
    <a href="#chat-workspace" className="skip-link">Skip to chat</a>
    <AppSidebar mode={mode} busy={busy} connected={Boolean(info?.available)} providerName={providerNames[provider]}
      theme={mounted ? resolvedTheme || "dark" : "dark"}
      onSettings={() => { setConnectionProvider(provider); setConnections(true); }}
      onTheme={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
      onNewChat={startNewChat} researchSource={researchSource} researchTab={researchTab}
      onResearchView={(source, tab) => { setResearchSource(source); if (tab) setResearchTab(tab); }}
      hasResearchResults={Boolean(latestResearch?.job && Object.keys(latestResearch.job.results).length)} />
    <SidebarInset id="chat-workspace" tabIndex={-1} className="studio-inset">
      <FloatingSidebarTrigger />
      {error && <div className="error-banner studio-error" role="alert"><Info size={15} /><span>{error}</span><button aria-label="Dismiss message" onClick={() => setError("")}><X size={14} /></button></div>}
      {children}
    </SidebarInset>
    <Dialog open={connections} onOpenChange={setConnections}><DialogContent className="connections-dialog"><DialogTitle className="dialog-title">Models & connections</DialogTitle><DialogDescription className="dialog-description">Choose a provider, then discover the models available to your account.</DialogDescription><div className="connection-provider-tabs">{Object.entries(providerNames).map(([id, name]) => <button key={id} className={cn(connectionProvider === id && "active")} onClick={() => { setConnectionProvider(id as Provider); setConnectionError(""); }}>{name}</button>)}</div>
      {connectionProvider !== "ollama" ? <div className="connection-key"><label htmlFor="provider-api-key">{providerNames[connectionProvider]} API key <span>{connectionInfo?.configured ? "Server key configured" : "Session override"}</span></label><input id="provider-api-key" type="password" autoComplete="off" spellCheck={false} value={keys[connectionProvider] || ""} onChange={event => setKeys(previous => ({ ...previous, [connectionProvider]: event.target.value }))} placeholder={connectionInfo?.configured ? "Leave empty to use the server key" : "Paste your API key"} /><p>Session keys stay in browser memory and are sent only to the local API. You can also set {connectionProvider === "groq" ? "GROQ_API_KEY" : "GEMINI_API_KEY"} in the server’s .env file.</p></div> : <p className="connection-description">Models are discovered from your local Ollama server. Start Ollama and install a chat model to connect.</p>}
      <Button variant="outline" className="w-full" disabled={discovering} onClick={refreshProvider}>{discovering ? <LoaderCircle className="spin" /> : <RefreshCw />} {discovering ? "Discovering models…" : "Refresh available models"}</Button><div className={cn("connection-status", connectionInfo?.available && "available")}><span className={cn("status-dot", !connectionInfo?.available && "offline")} />{connectionError || connectionInfo?.message || "Refresh to check this provider."}</div>
      <div className="setting-block"><label htmlFor="custom-model-id">Model ID</label><input id="custom-model-id" className="custom-model-input" value={models[connectionProvider] || connectionInfo?.default_model || ""} onChange={event => setModels(previous => ({ ...previous, [connectionProvider]: event.target.value }))} placeholder="Select a discovered model or enter its exact ID" /><p>You can use an exact model ID if discovery is unavailable.</p><Button className="mt-3 w-full" disabled={busy || !(models[connectionProvider] || connectionInfo?.default_model)} onClick={() => { setProvider(connectionProvider); setConnections(false); }}>Use {providerNames[connectionProvider]} <ArrowRight /></Button></div>
      <div className="setting-block"><label>Optimized retrieval scope</label><Select value={scope} onValueChange={setScope} disabled={busy}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="capsules_with_portals">Capsules + boundary facts</SelectItem><SelectItem value="capsules">Capsules only</SelectItem></SelectContent></Select><p>GraphRAG’s dense retrieval uses the separately configured embedding model. Changing the chat provider does not change the retriever.</p></div><div className="setting-row"><div><strong>Graph physics & animation</strong><p>Respects your system’s reduced-motion preference.</p></div><button role="switch" aria-label="Graph physics and animation" aria-checked={animate} className={cn("toggle", animate && "enabled")} onClick={() => setAnimate(value => !value)}><span /></button></div><span className="connection-api-note">Local API: {backend ? "connected" : "not connected"} · API keys are excluded from run exports.</span>
    </DialogContent></Dialog>
  </SidebarProvider></StudioViewContext.Provider>;
}
