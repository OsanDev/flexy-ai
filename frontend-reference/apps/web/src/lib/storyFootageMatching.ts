export type StoryBeatInput = {
  id: string;
  title: string;
  purpose: string;
  evidence?: string;
};

export type FootageSceneInput = {
  timestamp: number;
  description: string | null;
  objects: string[];
  actions: string[];
  available: boolean;
  confidence?: number;
  assetId?: string;
  assetName?: string;
};

export type StoryFootageMatch = {
  beatId: string;
  beatTitle: string;
  assetId?: string;
  assetName?: string;
  timestamp: number;
  score: number;
  confidence: "strong" | "possible" | "weak";
  matchedTerms: string[];
  reason: string;
};

const STOP_WORDS = new Set([
  "about", "after", "again", "also", "and", "are", "around", "before", "being",
  "between", "but", "can", "could", "does", "each", "from", "give", "have",
  "into", "just", "make", "more", "most", "need", "only", "other", "over",
  "same", "should", "some", "such", "than", "that", "the", "their", "them",
  "then", "there", "these", "they", "this", "those", "through", "with", "would",
  "your", "you", "story", "scene", "shot", "moment", "footage", "video",
]);

function terms(value: string): string[] {
  return value.toLowerCase().match(/[a-z0-9]{3,}/g)?.filter((word) => !STOP_WORDS.has(word)) ?? [];
}

export function matchStoryBeatsToFootage(
  beats: StoryBeatInput[],
  scenes: FootageSceneInput[],
): StoryFootageMatch[] {
  const usableScenes = scenes.filter((scene) =>
    scene.available && Number.isFinite(scene.timestamp) && scene.timestamp >= 0,
  );
  const reservedScenes = new Set<string>();
  return beats.map((beat) => {
    const beatTerms = [...new Set(terms(`${beat.title} ${beat.purpose} ${beat.evidence ?? ""}`))];
    const candidates = usableScenes.map((scene) => {
      const sceneText = [
        scene.description ?? "",
        ...scene.objects,
        ...scene.actions,
      ].join(" ");
      const sceneTerms = [...new Set(terms(sceneText))];
      const matchedTerms = beatTerms.filter((term) => sceneTerms.includes(term));
      const coverage = beatTerms.length ? matchedTerms.length / beatTerms.length : 0;
      const union = new Set([...beatTerms, ...sceneTerms]).size;
      const overlap = union ? matchedTerms.length / union : 0;
      const score = Math.round(Math.min(100, coverage * 75 + overlap * 25));
      return { scene, matchedTerms, score };
    }).sort((a, b) => b.score - a.score || a.scene.timestamp - b.scene.timestamp);
    const best = candidates.find(({ scene }) => !reservedScenes.has(`${scene.assetId ?? ""}:${scene.timestamp}`)) ?? candidates[0];
    if (best && best.score >= 8) reservedScenes.add(`${best.scene.assetId ?? ""}:${best.scene.timestamp}`);
    if (!best || best.score < 8) {
      return {
        beatId: beat.id,
        beatTitle: beat.title,
        assetId: best?.scene.assetId,
        assetName: best?.scene.assetName,
        timestamp: best?.scene.timestamp ?? 0,
        score: best?.score ?? 0,
        confidence: "weak" as const,
        matchedTerms: best?.matchedTerms ?? [],
        reason: "No clear wording match was found. Review scenes manually or add more detailed scene descriptions.",
      };
    }
    const confidence = best.score >= 45 ? "strong" : best.score >= 20 ? "possible" : "weak";
    return {
      beatId: beat.id,
      beatTitle: beat.title,
      assetId: best.scene.assetId,
      assetName: best.scene.assetName,
      timestamp: best.scene.timestamp,
      score: best.score,
      confidence,
      matchedTerms: best.matchedTerms,
      reason: best.matchedTerms.length
        ? `Matched scene evidence: ${best.matchedTerms.join(", ")}.`
        : "The match is based on limited shared wording and needs manual review.",
    };
  });
}
