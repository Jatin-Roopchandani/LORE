import { bigBookNote, finishPhrase, freeTierLine, roughParts } from "./freeTier";
import type { FreeTierPlan } from "./types";

const local = (y: number, m: number, d: number, h: number, min = 0) => new Date(y, m - 1, d, h, min).getTime();
const tier = (finish: number, extra: Partial<FreeTierPlan> = {}): FreeTierPlan => ({
  requests_left: 1100, today_left: 600, per_day: 1000, days: 1, finish_at: new Date(finish).toISOString(),
  runs_out_at_part: 612, rough: false, ...extra });

test("the Library's line: work, where the free limit runs out, and the finish in the reader's time", () => {
  const now = local(2026, 11, 17, 20);
  expect(freeTierLine(tier(local(2026, 11, 18, 9, 50)), 7200, now)).toBe(
    "Yaklaşık 2 sa sürer. Ücretsiz Gemini günlük limiti yaklaşık 600. parçada dolabilir; tahmini bitiş:"
    + " yarın 10:00 civarı. LORE otomatik devam eder.");
});

test("honest rounding: a rough guess says the part of the day; further out, days", () => {
  const now = local(2026, 11, 17, 20);
  expect(finishPhrase(new Date(local(2026, 11, 18, 9)).toISOString(), now, true)).toBe("yarın sabah");
  expect(finishPhrase(new Date(local(2026, 11, 20, 9)).toISOString(), now, false)).toBe("yaklaşık 3 gün içinde");
  expect(roughParts(612)).toBe(600);
  expect(roughParts(1057)).toBe(1050);
  expect(roughParts(40)).toBe(40);
});

test("past extraction the line says only that the limit runs out before it's done", () => {
  const now = local(2026, 11, 17, 20);
  expect(freeTierLine(tier(local(2026, 11, 18, 9), { runs_out_at_part: null }), null, now)).toBe(
    "Ücretsiz Gemini günlük limiti bitmeden dolabilir; tahmini bitiş: yarın 09:00 civarı."
    + " LORE otomatik devam eder.");
});

test("the upload's heads-up for a big book on the free tier", () => {
  const now = local(2026, 11, 17, 20);
  const note = { parts: 1057, days: 2, finish_at: new Date(local(2026, 11, 19, 10)).toISOString(), rough: true, sample: true };
  expect(bigBookNote(note, now)).toBe("Bu büyük bir kitap (yaklaşık 1.050 parça). Ücretsiz Gemini katmanında tahmini bitiş:"
    + " yaklaşık 2 gün içinde; LORE kendisi devam eder, bu sırada örnek kitabı keşfedebilirsin.");
  expect(bigBookNote({ ...note, sample: false, finish_at: new Date(local(2026, 11, 18, 10)).toISOString(), rough: false }, now))
    .toBe("Bu büyük bir kitap (yaklaşık 1.050 parça). Ücretsiz Gemini katmanında tahmini bitiş: yarın 10:00 civarı;"
      + " LORE kendisi devam eder.");
  expect(bigBookNote(undefined, now)).toBeNull();
});
