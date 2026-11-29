export type StorySequenceShotInput = {
  asset: { id: string; mime_type: string; duration: number | null };
  sourceStart: number;
  duration: number;
  transition: "none" | "fade";
};

export type StorySequenceClip = {
  id: string;
  mediaId: string;
  sourceStart: number;
  duration: number;
  timelineStart: number;
  trackIndex: 0;
  transition: "none" | "fade";
};

/**
 * Converts an approved story sequence into safe, contiguous timeline clips.
 * Invalid shots are skipped; unknown source duration is conservatively capped at 3s.
 */
export function buildStorySequenceDraft(
  shots: StorySequenceShotInput[],
  timelineStart: number,
  idPrefix: string,
): StorySequenceClip[] {
  if (!Number.isFinite(timelineStart) || timelineStart < 0 || !idPrefix.trim()) return [];
  let cursor = timelineStart;
  const clips: StorySequenceClip[] = [];

  shots.forEach(({ asset, sourceStart, duration, transition }, index) => {
    if (!asset || typeof asset.id !== "string" || !asset.id.trim()
      || typeof asset.mime_type !== "string" || !asset.mime_type.startsWith("video/")
      || !Number.isFinite(sourceStart) || !Number.isFinite(duration)
      || sourceStart < 0 || duration < 0.5) return;
    if (asset.duration !== null && (!Number.isFinite(asset.duration) || asset.duration <= sourceStart)) return;

    const remaining = asset.duration === null ? 3 : asset.duration - sourceStart;
    const safeDuration = Math.min(duration, remaining, 3);
    if (!Number.isFinite(safeDuration) || safeDuration < 0.5) return;

    clips.push({
      id: `${idPrefix}-${index}`,
      mediaId: asset.id.trim(),
      sourceStart,
      duration: safeDuration,
      timelineStart: cursor,
      trackIndex: 0,
      transition: transition === "fade" ? "fade" : "none",
    });
    cursor += safeDuration;
  });
  return clips;
}
