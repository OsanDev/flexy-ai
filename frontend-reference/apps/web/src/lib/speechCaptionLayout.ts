export type SpeechSegment = { id: string; start: number; end: number; text: string; speaker_id?: string; words?: Array<{ word: string; start: number; end: number }> };

export type SpeechCaptionCue = { start: number; end: number; text: string; wordTimed: boolean; wordTimings?: TimedWord[]; speakerId?: string };

type TimedWord = { word: string; start: number; end: number };

/**
 * Turn provider word timestamps into readable, compact caption cues.
 * If word timestamps are unavailable, preserve the provider's segment timing
 * rather than inventing word-level timing.
 */
export function buildSpeechCaptionCues(
  segments: SpeechSegment[],
  options: { maxWords?: number; maxCharacters?: number; maxDuration?: number } = {},
): SpeechCaptionCue[] {
  const maxWords = Math.max(1, Math.min(12, Math.floor(options.maxWords ?? 7)));
  const maxCharacters = Math.max(12, Math.min(80, Math.floor(options.maxCharacters ?? 42)));
  const maxDuration = Math.max(0.8, Math.min(8, options.maxDuration ?? 3.2));
  const cues: SpeechCaptionCue[] = [];

  for (const segment of segments) {
    const words: TimedWord[] = (segment.words ?? []).filter((word) =>
      typeof word.word === "string" && word.word.trim().length > 0 &&
      Number.isFinite(word.start) && Number.isFinite(word.end) && word.end > word.start,
    ).sort((a, b) => a.start - b.start);

    if (!words.length) {
      if (segment.text.trim() && Number.isFinite(segment.start) && Number.isFinite(segment.end) && segment.end > segment.start) {
        cues.push({ start: segment.start, end: segment.end, text: segment.text.trim(), wordTimed: false, ...(segment.speaker_id ? { speakerId: segment.speaker_id } : {}) });
      }
      continue;
    }

    let group: TimedWord[] = [];
    const flush = () => {
      if (!group.length) return;
      const text = group.map((word) => word.word.trim()).join(" ").replace(/\s+([,.;:!?])/g, "$1");
      const start = Math.max(segment.start, group[0].start);
      const end = Math.min(segment.end, group[group.length - 1].end);
      if (text && end > start) cues.push({ start, end, text, wordTimed: true, wordTimings: group.map((word) => ({ ...word })), ...(segment.speaker_id ? { speakerId: segment.speaker_id } : {}) });
      group = [];
    };

    for (const word of words) {
      const candidate = [...group, word];
      const candidateText = candidate.map((item) => item.word.trim()).join(" ");
      const duration = word.end - (group[0]?.start ?? word.start);
      const hasSentenceStop = /[.!?]["')\]]?$/.test(group[group.length - 1]?.word.trim() ?? "");
      if (group.length && (
        candidate.length > maxWords || candidateText.length > maxCharacters ||
        duration > maxDuration || hasSentenceStop
      )) flush();
      group.push(word);
    }
    flush();
  }

  return cues.sort((a, b) => a.start - b.start || a.end - b.end);
}


/**
 * Clip a generated cue to the retained source-media range before projecting it
 * onto the timeline. Word-timed cues drop words outside the range and rebuild
 * their visible text from the retained words; segment-only cues keep provider
 * text because there is no reliable word boundary to remove.
 */
export function clipSpeechCaptionCueToSourceRange(
  cue: SpeechCaptionCue,
  sourceStart: number,
  sourceEnd: number,
  timelineOffset = 0,
): { start: number; duration: number; text: string; wordTimings?: TimedWord[] } | null {
  if (!Number.isFinite(sourceStart) || !Number.isFinite(sourceEnd) ||
      !Number.isFinite(timelineOffset) || sourceStart < 0 || sourceEnd <= sourceStart) return null;

  const start = Math.max(cue.start, sourceStart);
  const end = Math.min(cue.end, sourceEnd);
  if (!Number.isFinite(start) || !Number.isFinite(end) || end - start <= 0.1) return null;

  if (!cue.wordTimed || !cue.wordTimings?.length) {
    return {
      start: Math.max(0, start + timelineOffset),
      duration: end - start,
      text: cue.text,
    };
  }

  const wordTimings = cue.wordTimings.flatMap((word) => {
    const wordStart = Math.max(word.start, sourceStart);
    const wordEnd = Math.min(word.end, sourceEnd);
    return wordEnd > wordStart
      ? [{ word: word.word, start: Math.max(0, wordStart + timelineOffset), end: Math.max(0, wordEnd + timelineOffset) }]
      : [];
  });
  if (!wordTimings.length) return null;

  const text = wordTimings.map((word) => word.word.trim()).join(" ").replace(/\\s+([,.;:!?])/g, "$1");
  const firstSourceStart = Math.max(start, cue.wordTimings[0].start, sourceStart);
  const lastSourceEnd = Math.min(end, cue.wordTimings[cue.wordTimings.length - 1].end, sourceEnd);
  const cueStart = Math.max(0, firstSourceStart + timelineOffset);
  const cueEnd = Math.max(0, lastSourceEnd + timelineOffset);
  if (!text || cueEnd - cueStart <= 0.1) return null;
  return { start: cueStart, duration: cueEnd - cueStart, text, wordTimings };
}
