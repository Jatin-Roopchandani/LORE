import { useEffect, useLayoutEffect } from "react";

// Before the first paint in a browser; React warns about layout effects when pre-rendering, where neither runs.
export const useBrowserLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;
