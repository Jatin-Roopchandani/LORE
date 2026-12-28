// The story map's markup: the full one on its page, and the strip a phone shows under the story. engine/storyGraph.ts
// places and lights it.
import { HOME } from "../../messages";
import { EDGES, kindOf, NODES, ON_AT_FIRST } from "./graphData";

export function StoryMap({ strip = false }: { strip?: boolean }) {
  const on = (id: (typeof NODES)[number]["id"]) => ON_AT_FIRST.includes(id);
  return (
    <div className="hp-graph" data-hp={strip ? "graph-strip" : "graph-full"}>
      <svg aria-hidden="true">
        {EDGES.map((e) => <line key={e.quote} data-hp="line" pathLength={1} className={on(e.from) && on(e.to) ? "is-on" : undefined} />)}
      </svg>
      {NODES.map((n) => (
        <div key={n.id} data-hp="node" className={`hp-node is-${kindOf(n.id)}${on(n.id) ? " is-on" : ""}`} aria-hidden={!on(n.id)}>
          {HOME.names[n.id][strip ? "short" : "full"]}
        </div>
      ))}
      {EDGES.map((e) => (
        <button key={e.quote} type="button" data-hp="label" tabIndex={on(e.from) && on(e.to) ? 0 : -1}
          className={`hp-elab${on(e.from) && on(e.to) ? " is-on" : ""}`}
          aria-label={HOME.quoteLabel(HOME.names[e.from].full, HOME.names[e.to].full, HOME.quotes[e.quote])}>
          {HOME.quotes[e.quote]}
        </button>
      ))}
    </div>
  );
}
