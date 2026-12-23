// The night sky behind the book: a slow constellation that answers when a name is lifted.
import { HOME } from "../../../messages";
import { Bag } from "./dom";

interface Star { x: number; y: number; z: number; a: number; r: number; hot: boolean; name?: string }

// Where the named stars sit, as fractions of the sky.
const SPOTS = [[0.07, 0.3], [0.1, 0.62], [0.93, 0.34], [0.89, 0.72], [0.05, 0.84], [0.95, 0.55], [0.12, 0.16], [0.88, 0.17], [0.04, 0.47], [0.92, 0.89]];

function glow(colour: string) {
  const sprite = document.createElement("canvas");
  sprite.width = sprite.height = 64;
  const q = sprite.getContext("2d")!, r = q.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, colour);
  r.addColorStop(1, "transparent");
  q.fillStyle = r;
  q.fillRect(0, 0, 64, 64);
  return sprite;
}

export function createSky(canvas: HTMLCanvasElement, bag: Bag, options: { reduced: boolean; busy: () => boolean }) {
  const context = canvas.getContext?.("2d");
  if (!context) return { pulse(_name: string) {} };
  const x = context, blue = glow("rgb(120 174 234/.55)"), amber = glow("rgb(235 170 60/.65)");
  let w = 0, h = 0, stars: Star[] = [], links: [number, number][] = [];
  let mx = 0, my = 0, px = 0, py = 0, seen = true, last = 0, pulses: { i: number; t: number }[] = [];

  function label(text: string, u: number, v: number, size: number, colour: string) {
    x.fillStyle = colour;
    x.font = `italic ${size}px 'Newsreader Variable',Newsreader,Georgia,serif`;
    x.textAlign = "center";
    x.fillText(text, u, v + 20);
  }

  function paint(t: number) {
    x.clearRect(0, 0, w, h);
    px += (mx - px) * 0.05;
    py += (my - py) * 0.05;
    const T = options.reduced ? 0 : t / 1000;
    const at = stars.map((n) => [n.x + Math.sin(T * 0.16 + n.a) * 14 * n.z + px * 24 * n.z, n.y + Math.cos(T * 0.13 + n.a * 1.7) * 12 * n.z + py * 18 * n.z]);
    x.lineWidth = 1;
    x.strokeStyle = "rgb(120 174 234/.19)";
    x.beginPath();
    for (const [a, b] of links) { x.moveTo(at[a][0], at[a][1]); x.lineTo(at[b][0], at[b][1]); }
    x.stroke();
    stars.forEach((n, i) => {
      const [u, v] = at[i], R = n.r * (n.hot ? 7 : 5);
      x.globalAlpha = n.hot ? 0.7 + 0.3 * Math.sin(T * 0.9 + n.a) : 0.55 * n.z;
      x.drawImage(n.hot ? amber : blue, u - R, v - R, R * 2, R * 2);
      x.globalAlpha = 0.4 + 0.5 * n.z;
      x.fillStyle = n.hot ? "#EBAA3C" : "#78AEEA";
      x.beginPath();
      x.arc(u, v, n.r, 0, 7);
      x.fill();
      if (n.name) { x.globalAlpha = 0.48; label(n.name, u, v, 15, "#C3D8F2"); }
    });
    pulses = pulses.filter((p) => t - p.t < 1600);
    for (const p of pulses) {
      const k = Math.max(0, (t - p.t) / 1600), [u, v] = at[p.i];
      x.globalAlpha = 1 - k;
      x.strokeStyle = "#EBAA3C";
      x.lineWidth = 2;
      x.beginPath();
      x.arc(u, v, 6 + k * 46, 0, 7);
      x.stroke();
      x.drawImage(amber, u - 34, v - 34, 68, 68);
      label(stars[p.i].name ?? "", u, v, 16, "#FFE3B0");
    }
    x.globalAlpha = 1;
  }

  function size() {
    const ratio = Math.min(1, window.devicePixelRatio || 1);
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = w * ratio;
    canvas.height = h * ratio;
    x.setTransform(ratio, 0, 0, ratio, 0, 0);
    // The same scatter every time.
    let seed = 7;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const phone = w <= 900, columns = phone ? 5 : 12, rows = 7;
    stars = [];
    for (let i = 0; i < columns; i++) {
      for (let j = 0; j < rows; j++) {
        stars.push({ x: ((i + 0.15 + random() * 0.7) / columns) * w, y: ((j + 0.15 + random() * 0.7) / rows) * h,
          z: 0.35 + random() * 0.65, a: random() * 7, r: 1.2 + random() * 1.8, hot: random() > 0.9 });
      }
    }
    if (!phone) HOME.sky.forEach((name, i) => stars.push({ x: SPOTS[i][0] * w, y: SPOTS[i][1] * h, z: 0.9, a: i, r: 3.2, hot: i % 4 === 2, name }));
    links = [];
    stars.forEach((a, i) => stars
      .map((b, j) => [Math.hypot(a.x - b.x, a.y - b.y), j])
      .filter(([d, j]) => j > i && d < (phone ? 150 : 200))
      .sort((p, q) => p[0] - q[0])
      .slice(0, a.name ? 3 : 2)
      .forEach(([, j]) => links.push([i, j])));
    paint(performance.now());
  }

  // Still when nothing happens: a full-screen repaint is only worth it for the pointer and for a name lighting up.
  function loop(t: number) {
    if (seen && !document.hidden && !options.busy() && t - last > 48 && (pulses.length || Math.abs(mx - px) + Math.abs(my - py) > 0.004)) {
      last = t;
      paint(t);
    }
    bag.frame(loop);
  }

  size();
  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(size);
    observer.observe(canvas);
    bag.add(() => observer.disconnect());
  }
  if (typeof IntersectionObserver === "function") {
    const observer = new IntersectionObserver((e) => { seen = e[0].isIntersecting; });
    observer.observe(canvas);
    bag.add(() => observer.disconnect());
  }
  if (!options.reduced) {
    bag.frame(loop);
    bag.listen(window, "pointermove", (e) => {
      if (e.pointerType !== "mouse") return;
      mx = e.clientX / window.innerWidth - 0.5;
      my = e.clientY / window.innerHeight - 0.5;
    }, { passive: true });
  }

  return {
    pulse(name: string) {
      const i = stars.findIndex((n) => n.name === name);
      if (i >= 0 && !options.reduced) pulses.push({ i, t: performance.now() });
    },
  };
}
