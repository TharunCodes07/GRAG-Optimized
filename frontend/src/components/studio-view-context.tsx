"use client";

import { createContext, useContext, type ReactNode } from "react";
import type { Catalog, ChatTurn, Mode, Result } from "@/lib/types";

type StudioView = {
  mode: Mode;
  busy: boolean;
  catalog: Catalog;
  conversation: ReactNode;
  researchSource: string;
  setResearchSource: (value: string) => void;
  researchTab: string;
  setResearchTab: (value: string) => void;
  latestResearch?: ChatTurn;
  graphTurn?: ChatTurn;
  graphResult?: Result;
  graphTab: string;
  setGraphTab: (value: string) => void;
  animate: boolean;
  setAnimate: (value: boolean) => void;
  evidenceOpen: boolean;
  setEvidenceOpen: (value: boolean) => void;
  evidenceSelection: number;
  instantSelection: boolean;
};

export const StudioViewContext = createContext<StudioView | null>(null);

export function useStudioView() {
  const value = useContext(StudioViewContext);
  if (!value) throw new Error("Studio pages must be rendered inside the shared studio layout.");
  return value;
}
