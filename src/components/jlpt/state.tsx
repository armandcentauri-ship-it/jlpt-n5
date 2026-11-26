"use client";

import React, { createContext, useCallback, useContext } from "react";
import type { ContentResponse, Grade, ProgressItem, WordItem, KanjiItem, PhraseItem } from "@/lib/types";
import { applySm2 } from "@/lib/srs";
import { useToast } from "@/hooks/use-toast";

export interface AppState {
  words: WordItem[];
  kanji: KanjiItem[];
  phrases: PhraseItem[];
  progressMap: Map<string, ProgressItem>; // clé `${itemType}:${itemId}`
  stats: ContentResponse["stats"];
  applyProgress: (p: ProgressItem) => void;
  bumpStats: (grade: number, mode: string, itemType: string) => void;
}

export const progressKey = (itemType: string, itemId: string) => `${itemType}:${itemId}`;

const Ctx = createContext<AppState | null>(null);

export function AppStateProvider({ value, children }: { value: AppState; children: React.ReactNode }) {
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAppState(): AppState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAppState doit être utilisé dans AppStateProvider");
  return v;
}

/** Construit la progression localisée depuis la réponse API. */
export function buildProgressMap(list: ProgressItem[]): Map<string, ProgressItem> {
  const m = new Map<string, ProgressItem>();
  for (const p of list) m.set(progressKey(p.itemType, p.itemId), p);
  return m;
}

/** Hook utilitaire : POST révision + mise à jour locale (optimiste) + réessai visible. */
export function useReview() {
  const { progressMap, applyProgress, bumpStats } = useAppState();
  const { toast } = useToast();
  const [pending, setPending] = React.useState(false);

  const submit = useCallback(
    async (itemType: "kanji" | "word" | "conj" | "phrase", itemId: string, grade: number, mode: string) => {
      bumpStats(grade, mode, itemType);

      /* mise à jour optimiste : l'aperçu des intervalles reste juste même si le
         réseau est lent, et une carte réussie au rattrapage « sort » immédiatement */
      const prev = progressMap.get(progressKey(itemType, itemId));
      const local = applySm2(prev, grade as Grade, new Date(), mode, itemType);
      applyProgress({
        id: prev?.id ?? "",
        itemType,
        itemId,
        ease: local.ease,
        intervalDays: local.intervalDays,
        reps: local.reps,
        lapses: local.lapses,
        dueAt: local.dueAt.toISOString(),
        lastReviewedAt: local.lastReviewedAt.toISOString(),
      });

      const send = async (): Promise<boolean> => {
        try {
          const res = await fetch("/api/review", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ itemType, itemId, grade, mode }),
          });
          if (res.ok) {
            const json = (await res.json()) as { progress?: ProgressItem };
            if (json.progress) applyProgress(json.progress);
            return true;
          }
          return false;
        } catch {
          return false;
        }
      };

      try {
        setPending(true);
        if (!(await send())) {
          /* un seul réessai automatique, puis un message visible : sans ça, une
             carte non enregistrée revient plus tôt que prévu sans explication */
          await new Promise((r) => setTimeout(r, 1500));
          if (!(await send())) {
            toast({
              title: "Progression non enregistrée",
              description: "Vérifie ta connexion — cette révision n'a pas été sauvegardée.",
              variant: "destructive",
            });
          }
        }
      } finally {
        setPending(false);
      }
    },
    [progressMap, applyProgress, bumpStats, toast]
  );

  return { submit, pending };
}
