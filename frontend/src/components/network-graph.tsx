"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type Simulation, type SimulationNodeDatum } from "d3-force";
import { useReducedMotion } from "motion/react";
import { Focus, Maximize2, Minus, MousePointer2, Network, Pause, Play, Plus, RotateCcw, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import type { Graph, GraphNode } from "@/lib/types";

type Node = GraphNode & SimulationNodeDatum;
type View = { x: number; y: number; scale: number };
const EMPTY: Graph = { nodes: [], edges: [], total_edges: 0, truncated: false };

export function EvidenceGraph({ graph = EMPTY, animate, onAnimate, large = false }: { graph?: Graph; animate: boolean; onAnimate: (value: boolean) => void; large?: boolean }) {
  const [size, setSize] = useState({ width: 800, height: 600 });
  const [view, setView] = useState<View>({ x: 0, y: 0, scale: 1 });
  const [selected, setSelected] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [labels, setLabels] = useState(false);
  const [, render] = useState(0);
  const container = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const simulation = useRef<Simulation<Node, undefined> | null>(null);
  const nodesRef = useRef<Node[]>([]);
  const drag = useRef<{ node?: Node; startX: number; startY: number; view: View; moved: boolean } | null>(null);
  const reduced = useReducedMotion();
  const active = animate && !reduced;
  const topologyKey = graph.nodes.map(node => node.id).join("|") + graph.edges.map(edge => edge.id).join("|");
  const nodeMap = new Map(nodesRef.current.map(node => [node.id, node]));
  const focus = hovered || selected;
  const neighbors = useMemo(() => {
    const ids = new Set<string>();
    if (focus) { ids.add(focus); graph.edges.forEach(edge => { if (edge.source === focus) ids.add(edge.target); if (edge.target === focus) ids.add(edge.source); }); }
    return ids;
  }, [focus, graph]);
  const selectedNode = graph.nodes.find(node => node.id === selected);
  const selectedEdges = graph.edges.filter(edge => edge.source === selected || edge.target === selected);

  useEffect(() => {
    if (!container.current) return;
    const observer = new ResizeObserver(entries => { const rect = entries[0].contentRect; setSize({ width: rect.width, height: rect.height }); });
    observer.observe(container.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const nodes: Node[] = graph.nodes.map(node => ({ ...node }));
    nodesRef.current = nodes;
    const links = graph.edges.map(edge => ({ source: edge.source, target: edge.target, evidence: edge.evidence !== false }));
    const dense = nodes.length > 30;
    const sim = forceSimulation(nodes)
      .force("link", forceLink<Node, typeof links[number]>(links).id(node => node.id).distance(link => link.evidence ? (dense ? 85 : 125) : 48).strength(.5))
      .force("charge", forceManyBody<Node>().strength(node => node.kind === "seed" ? -500 : node.evidence === false ? -75 : -260))
      .force("collide", forceCollide<Node>().radius(node => node.kind === "seed" ? 36 : node.evidence === false ? 13 : 29).iterations(2))
      .force("center", forceCenter(0, 0)).force("x", forceX<Node>(0).strength(.035)).force("y", forceY<Node>(0).strength(.055))
      .alphaDecay(.028).velocityDecay(.38);
    simulation.current = sim;
    sim.stop().tick(120);
    if (nodes.length) {
      const xs = nodes.map(node => node.x || 0), ys = nodes.map(node => node.y || 0);
      const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
      const scale = Math.max(.3, Math.min(1.2, (size.width - 90) / (maxX - minX + 130), (size.height - 160) / (maxY - minY + 80)));
      setView({ scale, x: -(minX + maxX) / 2 * scale, y: -(minY + maxY) / 2 * scale });
    }
    setSelected(null);
    let last = 0;
    sim.on("tick", () => { const now = performance.now(); if (now - last > 30) { render(value => value + 1); last = now; } });
    if (active) sim.alpha(.45).restart();
    render(value => value + 1);
    return () => { sim.stop(); };
    // Only new topology restarts layout; theme and stream updates preserve it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [topologyKey]);
  useEffect(() => { if (active) simulation.current?.alpha(.1).restart(); else simulation.current?.stop(); }, [active]);
  useEffect(() => {
    const element = svg.current;
    if (!element) return;
    const wheel = (event: WheelEvent) => { event.preventDefault(); setView(value => ({ ...value, scale: Math.max(.25, Math.min(3, value.scale * Math.exp(-event.deltaY * .001))) })); };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, []);

  function fit() {
    if (!nodesRef.current.length) return;
    const xs = nodesRef.current.map(node => node.x || 0), ys = nodesRef.current.map(node => node.y || 0);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const scale = Math.max(.25, Math.min(1.35, (size.width - 110) / (maxX - minX + 130), (size.height - 170) / (maxY - minY + 90)));
    setView({ scale, x: -(minX + maxX) / 2 * scale, y: -(minY + maxY) / 2 * scale }); setSelected(null);
  }
  const pointerUp = () => {
    const current = drag.current;
    if (current?.node) { if (!current.moved) setSelected(current.node.id); current.node.fx = null; current.node.fy = null; simulation.current?.alphaTarget(0); }
    else if (current && !current.moved) setSelected(null);
    drag.current = null;
  };

  return <div ref={container} className={cn("graph-canvas", "force-graph", large && "graph-large")}>
    <div className="graph-topline"><div className="graph-kicker"><span className="tiny-square" /> {graph.expanded ? "RETRIEVED CAPSULE NETWORK" : "EVIDENCE NETWORK"}</div><span className="mono graph-count">{graph.nodes.length} nodes <span>/</span> {graph.edges.length} links</span></div>
    <svg ref={svg} viewBox={`0 0 ${size.width} ${size.height}`} className="graph-svg" role="group" aria-label="Force-directed knowledge graph. Drag to pan, scroll to zoom, or select nodes to inspect facts."
      onPointerDown={event => { if (event.button !== 0) return; event.currentTarget.setPointerCapture(event.pointerId); drag.current = { startX: event.clientX, startY: event.clientY, view, moved: false }; }}
      onPointerMove={event => {
        const current = drag.current;
        if (!current) return;
        const dx = event.clientX - current.startX, dy = event.clientY - current.startY;
        if (Math.abs(dx) + Math.abs(dy) > 4) current.moved = true;
        if (current.node) {
          const bounds = svg.current?.getBoundingClientRect();
          current.node.fx = (event.clientX - (bounds?.left || 0) - size.width / 2 - view.x) / view.scale;
          current.node.fy = (event.clientY - (bounds?.top || 0) - size.height / 2 - view.y + 8) / view.scale;
          current.node.x = current.node.fx; current.node.y = current.node.fy;
          if (active) simulation.current?.alphaTarget(.08).restart();
          render(value => value + 1);
        } else setView({ ...current.view, x: current.view.x + dx, y: current.view.y + dy });
      }} onPointerUp={pointerUp} onPointerCancel={pointerUp}>
      <g transform={`translate(${size.width / 2 + view.x} ${size.height / 2 + view.y - 8}) scale(${view.scale})`}>
        {graph.edges.map((edge, index) => {
          const a = nodeMap.get(edge.source), b = nodeMap.get(edge.target);
          if (!a || !b) return null;
          const related = !focus || edge.source === focus || edge.target === focus;
          const evidence = edge.evidence !== false;
          const path = `M ${a.x || 0} ${a.y || 0} L ${b.x || 0} ${b.y || 0}`;
          return <g key={edge.id} opacity={related ? 1 : .08} className="graph-edge">
            <path d={path} fill="none" stroke={evidence ? "var(--graph-accent)" : "var(--graph-line)"} strokeWidth={focus && related ? 1.8 : evidence ? 1 : .6} strokeOpacity={focus && related ? .9 : evidence ? .45 : .38} />
            {active && evidence && index < 35 && <circle r="1.7" fill="var(--graph-accent)" opacity=".85"><animateMotion dur={`${3 + index % 5 * .5}s`} begin={`${index % 7 * -.7}s`} repeatCount="indefinite" path={path} /></circle>}
            {(labels && evidence || focus && related) && <g className="edge-label"><rect x={((a.x || 0) + (b.x || 0)) / 2 - edge.relation.length * 2.9 - 7} y={((a.y || 0) + (b.y || 0)) / 2 - 8} width={edge.relation.length * 5.8 + 14} height="16" rx="3" /><text x={((a.x || 0) + (b.x || 0)) / 2} y={((a.y || 0) + (b.y || 0)) / 2 + 3} textAnchor="middle">{edge.relation}</text></g>}
          </g>;
        })}
        {nodesRef.current.map(node => {
          const seed = node.kind === "seed", answer = node.kind === "answer", evidence = node.evidence !== false;
          const radius = seed ? 11 : answer ? 8 : evidence ? 6 : 3.8;
          const showLabel = seed || answer || neighbors.has(node.id) || evidence && view.scale >= .55 || labels;
          return <g key={node.id} transform={`translate(${node.x || 0} ${node.y || 0})`} role="button" tabIndex={0} aria-label={`${node.label}, ${node.kind}. Inspect connected facts.`} aria-pressed={selected === node.id}
            className={cn("graph-node", seed && "seed", answer && "answer", selected === node.id && "selected")} opacity={focus && !neighbors.has(node.id) ? .16 : 1}
            onPointerEnter={() => { if (!drag.current) setHovered(node.id); }} onPointerLeave={() => setHovered(null)}
            onPointerDown={event => { event.stopPropagation(); event.preventDefault(); event.currentTarget.setPointerCapture(event.pointerId); drag.current = { node, startX: event.clientX, startY: event.clientY, view, moved: false }; }}
            onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); setSelected(node.id); } }}>
            <title>{node.label}</title><circle r={radius + (seed ? 8 : 5)} fill="transparent" className="node-hitbox" />
            {(seed || selected === node.id) && <circle r={radius + 7} className="node-halo" />}
            <circle r={radius} className="node-body" style={!evidence ? { fill: "var(--graph-node-border)", stroke: "none", opacity: .65 } : undefined} />
            {seed && <circle r="3" className="node-center" />}
            {showLabel && <text y={radius + 16 / view.scale} textAnchor="middle" className="node-label force-node-label" style={{ fontSize: (seed ? 13 : 11) / view.scale, strokeWidth: 3 / view.scale }}>{node.label.length > 28 ? `${node.label.slice(0, 26)}…` : node.label}</text>}
          </g>;
        })}
      </g>
    </svg>
    {!graph.nodes.length && <div className="network-empty"><Network size={42} strokeWidth={.8} /><strong>The connections behind your answer.</strong><p>Send a message to explore the retrieved knowledge graph.</p><span className="mono">REAL ENTITIES. REAL RELATIONSHIPS.</span></div>}
    <div className="graph-bottomline"><div className="graph-legend"><span><i className="legend-seed" /> Seed entity</span><span><i className="legend-entity" /> Evidence</span>{graph.expanded && <span><i className="legend-context" /> Capsule context</span>}</div><span className="graph-hint"><MousePointer2 size={12} /> Drag · scroll · explore</span></div>
    {graph.nodes.length > 0 && <div className="graph-toolbar">
      <Tip label="Zoom in"><Button variant="ghost" size="icon" aria-label="Zoom in" onClick={() => setView(value => ({ ...value, scale: Math.min(3, value.scale * 1.2) }))}><Plus /></Button></Tip>
      <Tip label="Zoom out"><Button variant="ghost" size="icon" aria-label="Zoom out" onClick={() => setView(value => ({ ...value, scale: Math.max(.25, value.scale / 1.2) }))}><Minus /></Button></Tip>
      <div className="toolbar-divider" /><Tip label="Fit network"><Button variant="ghost" size="icon" aria-label="Fit network" onClick={fit}><Focus /></Button></Tip>
      <Tip label="Reheat physics"><Button variant="ghost" size="icon" aria-label="Reheat physics" onClick={() => { if (reduced) { simulation.current?.alpha(.65).tick(120).stop(); render(value => value + 1); } else { onAnimate(true); simulation.current?.alpha(.65).restart(); } }}><RotateCcw /></Button></Tip>
      <Tip label={animate ? "Pause animations" : "Play animations"}><Button variant="ghost" size="icon" aria-label={animate ? "Pause animations" : "Play animations"} onClick={() => onAnimate(!animate)}>{animate ? <Pause /> : <Play />}</Button></Tip>
      <Tip label="Toggle labels"><Button variant="ghost" size="icon" aria-label="Toggle labels" aria-pressed={labels} onClick={() => setLabels(value => !value)}><span className="mono text-xs">Aa</span></Button></Tip>
      <Tip label="Fullscreen graph"><Button variant="ghost" size="icon" aria-label="Fullscreen graph" onClick={() => { if (document.fullscreenElement) void document.exitFullscreen(); else void container.current?.requestFullscreen().catch(() => {}); }}><Maximize2 /></Button></Tip>
    </div>}
    {selectedNode && <div className="node-inspector"><button className="inspector-close" aria-label="Close node details" onClick={() => setSelected(null)}><X size={14} /></button><span className="eyebrow">{selectedNode.kind === "neighbor" ? "Capsule context" : selectedNode.kind} · {selectedEdges.length} connections</span><strong>{selectedNode.label}</strong>{selectedEdges.slice(0, 4).map(edge => <p key={edge.id}>{graph.nodes.find(node => node.id === edge.source)?.label} <span>→ {edge.relation} →</span> {graph.nodes.find(node => node.id === edge.target)?.label}</p>)}</div>}
    {graph.expanded && <span className="graph-truncated">Bright links are evidence. Faint links show capsule context.</span>}
  </div>;
}
