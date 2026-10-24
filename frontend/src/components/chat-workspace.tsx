"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowDownToLine, BookOpen, Network, X } from "lucide-react";
import { useIsMobile } from "@/hooks/use-mobile";
import { useStudioView } from "@/components/studio-view-context";
import { EvidenceGraph } from "@/components/network-graph";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tip } from "@/components/ui/tooltip";
import { downloadJson } from "@/lib/api";
import { cn } from "@/lib/utils";

function EvidencePanel({ mobile = false }: { mobile?: boolean }) {
  const { graphResult, graphTurn, graphTab, setGraphTab, animate, setAnimate, setEvidenceOpen, evidenceSelection, instantSelection } = useStudioView();
  const reduced = useReducedMotion();
  const shouldAnimate = animate && !reduced && !instantSelection;
  return <div className="question-evidence-panel" id="question-evidence-panel">
    <div className="evidence-question-heading"><div><span className="eyebrow">QUESTION EVIDENCE</span><p title={graphTurn?.question}>{graphTurn?.question}</p></div>{!mobile && <Button variant="ghost" size="icon" aria-label="Close evidence panel" onClick={() => setEvidenceOpen(false)}><X /></Button>}</div>
    <Tabs value={graphTab} onValueChange={setGraphTab} className="question-evidence-tabs"><div className="evidence-panel-nav"><TabsList><TabsTrigger value="network"><Network size={13} /> Graph</TabsTrigger><TabsTrigger value="facts"><BookOpen size={13} /> Evidence</TabsTrigger></TabsList>{graphResult && <Tip label="Export evidence"><Button variant="ghost" size="icon" aria-label="Export evidence" onClick={() => downloadJson(graphTurn?.job, "metaqa-chat-evidence.json")}><ArrowDownToLine /></Button></Tip>}</div>
      <TabsContent value="network" className="network-panel"><AnimatePresence mode="wait" initial={false}><motion.div key={`${graphTurn?.id}-${evidenceSelection}`} className="network-reveal" initial={shouldAnimate ? { opacity: 0, x: 14, filter: "blur(3px)" } : false} animate={{ opacity: 1, x: 0, filter: "blur(0px)" }} exit={shouldAnimate ? { opacity: 0, x: -6 } : { opacity: 0 }} transition={{ duration: shouldAnimate ? .23 : 0, ease: [.22, 1, .36, 1] }}><EvidenceGraph graph={graphResult?.graph} animate={animate} onAnimate={setAnimate} large /></motion.div></AnimatePresence></TabsContent>
      <TabsContent value="facts" className="chat-evidence-list">{graphResult ? <><span className="eyebrow">{graphResult.evidence_count} RETRIEVED FACTS</span><div className="facts-list">{graphResult.evidence.map((fact, index) => <div key={`${fact.id}-${index}`}><span className="fact-rank mono">{String(index + 1).padStart(2, "0")}</span><p>{fact.text}<code>{fact.id}</code></p></div>)}</div></> : <div className="evidence-empty"><BookOpen size={25} /><p>No evidence is available for this question.</p></div>}</TabsContent>
    </Tabs><div className="evidence-panel-footer"><span><span className="status-dot" /> {graphResult ? `${graphResult.evidence_count} facts · ${graphResult.capsule_count} capsules` : "MetaQA evidence"}</span><span className="mono">LIVE EVIDENCE</span></div>
  </div>;
}

export function ChatWorkspace() {
  const { conversation, evidenceOpen, setEvidenceOpen, graphResult, animate, instantSelection } = useStudioView();
  const mobile = useIsMobile();
  const reduced = useReducedMotion();
  const open = evidenceOpen && Boolean(graphResult);
  const shouldAnimate = animate && !reduced && !instantSelection;
  return <div className={cn("chat-route-layout", open && !mobile && "has-evidence")}>
    <motion.section className="conversation-stage" layout="position" transition={{ type: "spring", duration: shouldAnimate ? .4 : 0, bounce: 0 }} aria-label="MetaQA chat">{conversation}</motion.section>
    {mobile ? <Sheet open={open} onOpenChange={setEvidenceOpen}><SheetContent side="right" className="mobile-evidence-sheet"><SheetTitle className="sr-only">Question evidence</SheetTitle><SheetDescription className="sr-only">Retrieved graph and facts for the selected chat question.</SheetDescription><EvidencePanel mobile /></SheetContent></Sheet> : <AnimatePresence initial={false}>{open && <motion.aside className="evidence-drawer" aria-label="Selected question evidence" initial={shouldAnimate ? { opacity: 0, x: 48 } : false} animate={{ opacity: 1, x: 0 }} exit={shouldAnimate ? { opacity: 0, x: 20 } : { opacity: 0 }} transition={{ type: "spring", duration: shouldAnimate ? .42 : 0, bounce: 0 }}><EvidencePanel /></motion.aside>}</AnimatePresence>}
  </div>;
}
