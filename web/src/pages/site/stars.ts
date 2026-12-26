import { SITE } from "../../messages";

// 312 -> "300+", 1250 -> "1.2k+": rounded down to the hundred. Under a hundred, the number itself.
export function formatStars(raw: string | null | undefined): string {
  const count = Number(raw);
  if (!raw || !Number.isInteger(count) || count < 0) return SITE.starsFallback;
  if (count < 100) return String(count);
  const hundreds = Math.floor(count / 100);
  return hundreds < 10 ? `${hundreds}00+` : `${hundreds / 10}k+`;
}
