export type System = "normal_grag" | "optimized_grag";
export type Mode = "demo" | "research";
export type Provider = "ollama" | "groq" | "gemini";
export type ProviderInfo = { id: Provider; name: string; configured: boolean; available: boolean; models: { id: string; name: string }[]; default_model: string; message: string };
export type GraphNode = { id: string; label: string; kind: string; depth: number; evidence?: boolean };
export type GraphEdge = { id: string; source: string; target: string; relation: string; score: number; evidence?: boolean };
export type Graph = { nodes: GraphNode[]; edges: GraphEdge[]; total_edges: number; truncated: boolean; expanded?: boolean; evidence_edges?: number };
export type Result = {
  system: System; answer: string; answers: string[]; answer_origin: string;
  latency_ms: number; cpu_ms: number | null; context_chars: number; evidence_count: number;
  capsule_count: number; embedding_calls: number | null; llm_calls: number | null;
  stage_ms: Record<string, number>; graph: Graph;
  evidence: { id: string; text: string; score: number }[]; context: string;
  details: Record<string, unknown>; protocol?: string; index_seconds?: number; source_file?: string;
  retrieval_ms?: number; generation_ms?: number; first_token_ms?: number | null;
  provider?: Provider; model?: string; usage?: { input_tokens?: number; output_tokens?: number };
};
export type Experiment = {
  id: string; question: string; hop: number; source: string; source_file: string;
  protocol: string; paired_protocol: boolean; results: Partial<Record<System, Result>>;
};
export type Benchmark = {
  hop: number; system: System; queries: number; mean_ms: number; p50_ms: number; p95_ms: number;
  context_recall: number | null; support_recall: number | null; context_chars: number;
  evidence_count: number; stage_ms: Record<string, number>; latencies: number[];
  source_file: string; protocol: string; paired_protocol: boolean;
};
export type Catalog = { name: string; version: string; description: string; provenance: string; questions: Experiment[]; benchmarks: Benchmark[] };
export type Job = {
  id: string; status: "queued" | "running" | "complete" | "failed" | "cancelled";
  phase: string; progress: number; source: string;
  results: Partial<Record<System, Result>>; errors: Partial<Record<System, string>>;
  drafts: Partial<Record<System, string>>; system_status: Partial<Record<System, string>>;
  retrieval_question: string; preparation_ms: number;
};
export type ChatTurn = { id: string; question: string; mode: Mode; provider: Provider; model: string; job: Job | null; status: "pending" | "complete" | "failed" | "cancelled"; error?: string };
export const systemNames: Record<System, string> = { normal_grag: "GraphRAG", optimized_grag: "Optimized" };
