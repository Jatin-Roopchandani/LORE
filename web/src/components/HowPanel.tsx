import type { AskState } from "../askReducer";
import { DEEP } from "../messages";

export function HowPanel({ state, showInternals }: { state: AskState; showInternals: boolean }) {
  const r = state.result;
  if (!r) return null;
  const byN = new Map(r.passages.map((p) => [p.n, p.chunk_id]));
  const cited = new Set(r.claims.map((c) => byN.get(c.passage)).filter(Boolean));
  const seeds = [...new Map(state.seeds.flat().map((s) => [s.id, s.name])).values()];
  const relationships = state.edges.reduce((a, pe) => a + (pe?.total ?? 0), 0);
  const parts = state.subQuestions.length ? state.subQuestions : r.sub_questions;
  return (
    <details className="how">
      <summary>Bu cevap nasıl bulundu?</summary>
      <dl>
        <dt>Parçalar</dt><dd>{parts.map((s, i) => <div key={i}>{s}</div>)}</dd>
        <dt>Grafik araması</dt><dd><code>{r.template ?? "yok"}</code>{` · ${relationships} ilişki`}</dd>
        <dt>Başlangıç varlıkları</dt><dd>{seeds.join(", ") || "yok"}</dd>
        <dt>Okunan pasajlar</dt><dd>{`${r.passages.length} (${r.claims.length} iddia, ${cited.size} pasajı alıntılıyor)`}</dd>
        {(r.requests ?? 0) > 0 && <><dt>{DEEP.requests}</dt><dd>{DEEP.requestCount(r.requests!)}</dd></>}
        {showInternals && <><dt>Modeller</dt><dd><code>{r.selection_model ?? "yok"}</code> aramayı seçti; <code>{r.model ?? "yok"}</code> cevabı yazdı</dd></>}
      </dl>
    </details>
  );
}
