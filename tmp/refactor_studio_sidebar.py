from pathlib import Path

path = Path('frontend/src/components/chat-studio.tsx')
source = path.read_text(encoding='utf-8')

def replace_once(old, new):
    global source
    assert source.count(old) == 1, f'Expected one match: {old[:90]}'
    source = source.replace(old, new, 1)

replace_once('import dynamic from "next/dynamic";', 'import { usePathname } from "next/navigation";')
replace_once('import { SavedResearch } from "@/components/saved-research";', 'import { AppSidebar, FloatingSidebarTrigger } from "@/components/app-sidebar";\nimport { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";\nimport { StudioViewContext } from "@/components/studio-view-context";')
source = source.replace('const Analytics = dynamic(() => import("@/components/analytics"), { loading: () => <div className="analytics-loading">Loading analytics…</div> });\n', '')
replace_once('export function ChatStudio({ catalog }: { catalog: Catalog }) {\n  const [mode, setMode] = useState<Mode>("demo");', '''export function ChatStudio({ catalog, children }: { catalog: Catalog; children: React.ReactNode }) {
  const pathname = usePathname();
  const mode: Mode = pathname.startsWith("/research") ? "research" : "demo";''')
replace_once('  const [activeGraphId, setActiveGraphId] = useState<string | null>(null);', '''  const [activeGraphId, setActiveGraphId] = useState<string | null>(null);
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [evidenceSelection, setEvidenceSelection] = useState(0);
  const [instantSelection, setInstantSelection] = useState(false);''')
replace_once('  const lifecycle = useRef(0);', '  const lifecycle = useRef(0);\n  const autoOpenedEvidence = useRef(new Set<string>());')
replace_once('  const latest = visible.at(-1);', '  const latest = visible.at(-1);\n  const activeRun = turns.findLast(turn => turn.status === "pending");')
replace_once('  const latestResearch = turns.filter(turn => turn.mode === "research" && turn.job).at(-1);', '''  const latestResearch = turns.filter(turn => turn.mode === "research" && turn.job).at(-1);
  const graphHasEvidence = Boolean(graphResult && (graphResult.graph.nodes.length || graphResult.evidence_count));

  useEffect(() => {
    if (mode !== "demo" || !graphTurn?.id || !graphHasEvidence || autoOpenedEvidence.current.has(graphTurn.id)) return;
    autoOpenedEvidence.current.add(graphTurn.id);
    setInstantSelection(false);
    setEvidenceOpen(true);
  }, [mode, graphTurn?.id, graphHasEvidence]);''')
replace_once('  function updateTurn(id: string, values: Partial<ChatTurn>)', '''  function selectQuestion(id: string, instant = false) {
    const selected = turns.find(turn => turn.id === id);
    setActiveGraphId(id);
    setGraphTab("network");
    setInstantSelection(instant);
    setEvidenceSelection(value => value + 1);
    setEvidenceOpen(Boolean(selected?.job?.results.optimized_grag));
    if (selected?.job?.results.optimized_grag) autoOpenedEvidence.current.add(id);
  }

  function updateTurn(id: string, values: Partial<ChatTurn>)''')
replace_once('    setTurns(previous => [...previous, turn]); setActiveGraphId(localId); setQuestion(""); setError(""); setBusy(true); followScroll.current = true;', '''    setTurns(previous => [...previous, turn]);
    if (mode === "demo") { setActiveGraphId(localId); setEvidenceOpen(false); }
    setQuestion(""); setError(""); setBusy(true); followScroll.current = true;''')
replace_once('    if (!latest?.job) return;\n    try { const job = await api<Job>(`/runs/${latest.job.id}`, { method: "DELETE" }); updateTurn(latest.id, { job, status: "cancelled" }); }', '    if (!activeRun?.job) return;\n    try { const job = await api<Job>(`/runs/${activeRun.job.id}`, { method: "DELETE" }); updateTurn(activeRun.id, { job, status: "cancelled" }); }')
replace_once('disabled={busy ? !latest?.job : question.trim().length < 3 || !model}', 'disabled={busy ? !activeRun?.job : question.trim().length < 3 || !model}')
replace_once('<div className="user-message"><span className="user-avatar">You</span><p>{turn.question}</p></div>', '''<div className="user-message"><span className="user-avatar">You</span>{turn.mode === "demo" ? <button type="button" className="question-select" disabled={!turn.job?.results.optimized_grag} onClick={event => selectQuestion(turn.id, event.detail === 0)} aria-label={`Show evidence for: ${turn.question}`} aria-pressed={evidenceOpen && graphTurn?.id === turn.id} aria-controls={evidenceOpen ? "question-evidence-panel" : undefined}><span>{turn.question}</span><Network size={14} className="question-evidence-icon" /></button> : <p>{turn.question}</p>}</div>''')
replace_once('showGraph={turn.mode === "demo" ? () => { setActiveGraphId(turn.id); setGraphTab("network"); } : undefined}', 'showGraph={turn.mode === "demo" ? (instant) => selectQuestion(turn.id, instant) : undefined}')

dialog_start = source.index('    <Dialog open={connections}')
dialog_end = source.rindex('</Dialog>') + len('</Dialog>')
dialog = source[dialog_start:dialog_end]
return_start = source.index('  return <div className={cn("studio", "chat-studio"')
source = source[:return_start] + '''  const startNewChat = () => {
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
''' + dialog + '''
  </SidebarProvider></StudioViewContext.Provider>;
}
'''
path.write_text(source, encoding='utf-8')
print('Updated shared studio shell, question selection, and evidence lifecycle.')
