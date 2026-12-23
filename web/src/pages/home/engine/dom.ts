// What the engine starts, it stops: every listener, timer, frame and observer goes through one bag, and dispose()
// empties it.
export interface Bag {
  listen<K extends keyof WindowEventMap>(target: Window, type: K, fn: (e: WindowEventMap[K]) => void, options?: AddEventListenerOptions): void;
  listen<K extends keyof HTMLElementEventMap>(target: HTMLElement, type: K, fn: (e: HTMLElementEventMap[K]) => void, options?: AddEventListenerOptions): void;
  listen(target: EventTarget, type: string, fn: (e: Event) => void, options?: AddEventListenerOptions): void;
  timeout(fn: () => void, ms: number): number;
  clear(id: number): void;
  frame(fn: (now: number) => void): number;
  add(cleanup: () => void): void;
  readonly disposed: boolean;
  dispose(): void;
}

export function createBag(): Bag {
  const cleanups: (() => void)[] = [];
  const timers = new Set<number>(), frames = new Set<number>();
  let disposed = false;
  return {
    listen(target: EventTarget, type: string, fn: (e: never) => void, options?: AddEventListenerOptions) {
      target.addEventListener(type, fn as EventListener, options);
      cleanups.push(() => target.removeEventListener(type, fn as EventListener, options));
    },
    timeout(fn, ms) {
      const id = window.setTimeout(() => { timers.delete(id); fn(); }, ms);
      timers.add(id);
      return id;
    },
    clear(id) { timers.delete(id); window.clearTimeout(id); },
    frame(fn) {
      if (disposed) return 0;
      const id = window.requestAnimationFrame((now) => { frames.delete(id); fn(now); });
      frames.add(id);
      return id;
    },
    add(cleanup) { cleanups.push(cleanup); },
    get disposed() { return disposed; },
    dispose() {
      disposed = true;
      timers.forEach((id) => window.clearTimeout(id));
      frames.forEach((id) => window.cancelAnimationFrame(id));
      timers.clear();
      frames.clear();
      cleanups.splice(0).forEach((fn) => fn());
    },
  };
}

// The element marked data-hp="name" under `root`.
export function part<T extends Element = HTMLElement>(root: ParentNode, name: string): T {
  const el = root.querySelector<T>(`[data-hp="${name}"]`);
  if (!el) throw new Error(`homepage: no element data-hp="${name}"`);
  return el;
}

export const parts = <T extends Element = HTMLElement>(root: ParentNode, name: string): T[] =>
  [...root.querySelectorAll<T>(`[data-hp="${name}"]`)];

// element.animate where there is one (not in the test DOM).
export function animate(el: Element, frames: Keyframe[], options: KeyframeAnimationOptions, done?: () => void) {
  if (typeof el.animate !== "function") { done?.(); return; }
  const a = el.animate(frames, options);
  if (done) a.onfinish = done;
}
