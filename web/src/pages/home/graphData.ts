// The story map of the first spread: who is on it, where, and which sentence says they are linked.
import { HOME, PersonOrPlace } from "../../messages";

export type Spot = [x: number, y: number]; // percent of the map's box
export interface StoryNode { id: PersonOrPlace; kind: "person" | "place"; wide: Spot; phone: Spot; strip: Spot }
export interface StoryEdge { from: PersonOrPlace; to: PersonOrPlace; quote: keyof typeof HOME.quotes; sentence: number; wideAt: number; phoneAt: number }

export const NODES: StoryNode[] = [
  { id: "watson", kind: "person", wide: [46, 52], phone: [36, 56], strip: [45, 48] },
  { id: "stamford", kind: "person", wide: [24, 31], phone: [24, 29], strip: [22, 76] },
  { id: "barts", kind: "place", wide: [14, 7], phone: [17, 6], strip: [13, 20] },
  { id: "criterion", kind: "place", wide: [22, 82], phone: [26, 87], strip: [52, 86] },
  { id: "holmes", kind: "person", wide: [74, 42], phone: [74, 41], strip: [76, 52] },
  { id: "afghanistan", kind: "place", wide: [68, 8], phone: [70, 8], strip: [63, 13] },
  { id: "baker", kind: "place", wide: [76, 76], phone: [75, 78], strip: [80, 72] },
];

export const EDGES: StoryEdge[] = [
  { from: "stamford", to: "watson", quote: "dresser", sentence: 1, wideAt: 0.5, phoneAt: 0.55 },
  { from: "stamford", to: "barts", quote: "atBarts", sentence: 1, wideAt: 0.5, phoneAt: 0.5 },
  { from: "watson", to: "criterion", quote: "atBar", sentence: 0, wideAt: 0.55, phoneAt: 0.55 },
  { from: "stamford", to: "holmes", quote: "introducing", sentence: 2, wideAt: 0.44, phoneAt: 0.48 },
  { from: "watson", to: "afghanistan", quote: "beenIn", sentence: 3, wideAt: 0.64, phoneAt: 0.72 },
  { from: "holmes", to: "baker", quote: "suite", sentence: 4, wideAt: 0.5, phoneAt: 0.5 },
];

// On the map before the reader does anything; then these lift from the story, in order.
export const ON_AT_FIRST: PersonOrPlace[] = ["watson", "stamford", "barts"];
export const LIFT_ORDER: PersonOrPlace[] = ["criterion", "holmes", "afghanistan", "baker"];
export const kindOf = (id: PersonOrPlace) => NODES.find((n) => n.id === id)!.kind;
