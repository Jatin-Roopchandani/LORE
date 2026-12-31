import { isSelfhost } from "./routing";
import { aspectLabel, prettyPredicate } from "./predicates";
import type { ApiError, Depth, EmptyReason, StepName } from "./types";

// `settings`: a Settings tab that fixes it (a link to `#settings/<tab>` is shown under the message).
export interface Msg { text: string; retry?: boolean; command?: string; settings?: "providers" | "usage" }
export const DIAGNOSE_COMMAND = 'docker compose exec lore lore diagnose "test"';

export const STEP_LABEL: Record<StepName, string> = {
  split: "Soru parçalara ayrılıyor", seeds: "Başlangıç varlıkları bulunuyor", search: "Bilgi ağı taranıyor",
  rank: "Pasajlar sıralanıyor", write: "Cevap yazılıyor", compose: "Cevap düzenleniyor", check: "İddialar pasajlarla doğrulanıyor",
};

export const STAGE_LABEL: Record<string, string> = {
  chunk: "Pasajlara ayrılıyor", extract: "Pasajlar okunuyor", load: "Bilgi ağı kuruluyor",
  remove: "Ağdan çıkarılıyor", reassign: "Dünya değiştiriliyor",
  disambiguate: "Aynı isimler birleştiriliyor", beats: "Olay akışı çıkarılıyor", codex: "Varlık profilleri yazılıyor", ready: "Tamamlanıyor",
};

// Deep answers: the Deep dive toggle, the sectioned answer and its steps.
export const DEEP = {
  toggleLabel: "Derin analiz",
  options: { auto: "Otomatik", deep: "Açık", focused: "Kapalı" } as Record<Depth, string>,
  toggleHint: {
    auto: "LORE sorunun uzun, bölümlü bir cevap gerektirip gerektirmediğine kendisi karar verir.",
    deep: "Her soru için uzun ve bölümlü bir analiz hazırlanır.",
    focused: "Her soru için kısa ve öz bir cevap verilir.",
  } as Record<Depth, string>,
  costNote: "Derin bir analiz yapay zeka sağlayıcından birkaç düzine istek harcayabilir.",
  contents: "İçindekiler",
  writing: "Yazılıyor…",
  claimsOnly: "Doğrulanan gerçekler gösteriliyor; yazılan bölüm doğrulamadan geçemedi.",
  // An interpretive answer's short answer: the block at the top, one sentence per interpretive part.
  shortAnswer: "Kısa cevap",
  // The one muted line that ends an answer with sections that failed or found nothing (they are not shown).
  unwritten: (n: number) => `${n} bölüm yazılamadı`,
  skipped: { budget: "Yazılmadı: tek cevap için istek sınırına ulaşıldı.",
    reserve: "Yazılmadı: bugünkü kalan hak diğer sorular için ayrıldı.",
    stopped: "Yazılmadı: cevabı durdurdun." },
  requests: "Kullanılan istek",
  requestCount: (n: number) => `${n} istek`,
};

export const STEPS_DEEP = {
  plan: "Bölümler planlanıyor",
  // A recap: the story's span gathered in order (its chapters and story beats) before its sections are written.
  recap: "Hikâye sırayla toplanıyor",
  // A story-map answer: every story beat the reader has read, read once, before its sections are planned.
  storymap: "Hikâyenin okunan kısmı inceleniyor",
  section: (n: number, heading: string | null) => heading ? `Bölüm ${n}: ${heading}` : `Bölüm ${n}`,
  group: (question: string) => question,
  // The steps panel once the answer has landed: one line that opens it.
  summary: (parts: number, sections: number, seconds: number) =>
    ["Nasıl bulundu", `${parts} parça`,
      ...(sections > 0 ? [`${sections} bölüm`] : []), `${seconds} sn`].join(" \u00b7 "),
  // The list of the question's parts and, for an interpretive part, the lenses it was looked at through.
  splitLabel: "Soru ayrıldı",
  split: (parts: number) => `Soru ayrıldı \u00b7 ${parts} parça`,
  lensLabel: "incelenen açı:",
  // The mark of a section that could not be written, or was not written (budget, or nothing found).
  failed: "yazılamadı",
  skipped: "yazılmadı",
  lensDetail: (entities: number, relationships: number) =>
    `${entities} varlık \u00b7 ${relationships} ilişki`,
  partsLabel: "Sorunun parçaları",
};

// "A, B and C".
const listOf = (items: string[]) =>
  items.length <= 2 ? items.join(" ve ") : `${items.slice(0, -1).join(", ")} ve ${items[items.length - 1]}`;

// The reading progress: the header control, its list of books, the line under it and the note an answer carries.
// Books still being processed: not searchable until processing reaches the load stage. The ask box warns before a
// question (from the Library's book status), and an answer that found nothing says which book, how far it got and
// when it continues, from the answer's `processing` list (lore/query/processing.py).
export const PROCESSING = {
  // The server's empty answer in a scope that also has ready books starts with `readyEmptyServer` (READY_EMPTY in
  // lore/query/processing.py, character for character); the chat then leads with `readyEmpty`.
  readyEmptyServer: "Hazır olan kitaplarda bunu cevaplamaya yetecek bilgi yok.",
  readyEmpty: "Hazır olan kitaplarda bunu cevaplamaya yetecek bilgi yok.",
  // "(969 of 1,051 parts read)": the reading stage; any other stage is named with its count.
  partsRead: (done: number, total: number) => `${done.toLocaleString("tr-TR")} / ${total.toLocaleString("tr-TR")} parça okundu`,
  stageCount: (label: string, done: number, total: number) =>
    `${label}, ${done.toLocaleString("tr-TR")} / ${total.toLocaleString("tr-TR")}`,
  stillBeing: (progress: string | null) =>
    `hâlâ işleniyor${progress ? ` (${progress})` : ""}, bu yüzden henüz aranamıyor.`,
  notStarted: "henüz işlenmediği için aranamıyor.",
  running: "Şu an işleniyor.",
  // The same wording as the Library's paused row (LIBRARY.resumesAfter).
  resumesAfter: (time: string, left: string) => `LORE ${time} sonrasında (${left} içinde) otomatik devam edecek.`,
  resumingSoon: "LORE birazdan devam edecek.",
  pausedKey: "Ayarlar'da yapay zeka API anahtarı düzeltilene kadar duraklatıldı.",
  failed: "İşleme hata ile durdu: Kütüphane'den Tekrar Dene'ye bas.",
  paused: "Duraklatıldı: Kütüphane'den Devam Et'e bas.",
  // In the answer's place while nothing in scope can answer: how long is left.
  timeLeft: (left: string) => `Yaklaşık ${left.replace(/^~/, "")}.`,
  waitingWindow: (time: string) => `Gece ${time}'te başlayacak.`,
  waitingWindowNote: "İşleme penceresi dışında; otomatik olarak gece başlayacak.",
  askAgain: (_n: number) => "Hazır olunca tekrar sorabilirsin.",
  // Under an answer the ready books gave: the unready ones were not searched.
  leftOut: "hâlâ işlendiği için bu cevapta yer almadı.",
  noteLabel: "Hâlâ işlenen kitaplar",
  // The ask box, before a question: "Les Misérables is still being processed, so questions about it will work once
  // it's ready (969/1,051)."
  askOne: (progress: string | null) =>
    `hâlâ işleniyor; tamamlanınca bu kitap hakkında soru sorabileceksin${progress ? ` (${progress})` : ""}.`,
  askOneNotStarted: "henüz işlenmedi; işlenince soru sorabileceksin.",
  askMany: (n: number) => `${n} kitap hâlâ işleniyor; tamamlanınca haklarında soru sorabileceksin:`,
  askCount: (done: number, total: number) => `${done.toLocaleString("tr-TR")}/${total.toLocaleString("tr-TR")}`,
};

// A question naming a book whose title is also a name in the story: the other reading, one click away.
export const ALTERNATE = {
  noteLabel: "Bu sorunun diğer yorumu",
  separator: " \u00b7 ",
};

export const POSITION = {
  label: "Okuma ilerlemesi",
  heading: (world: string) => `İlerlemen \u00b7 ${world}`,
  allWorlds: "Tüm dünyalar",
  states: { finished: "Bitti", reading: "Okunuyor", not_started: "Başlanmadı" } as Record<"finished" | "reading" | "not_started", string>,
  // A book's place in its series, under its title (the series is not named again when the world bears its name).
  seriesTag: (series: string, index: number, sameAsWorld: boolean) => (sameAsWorld ? `Kitap ${index}` : `${series} · kitap ${index}`),
  chapterLabel: "Bölüm",
  chapterLabelFor: (title: string) => `${title} kitabında geldiğin bölüm`,
  chapterOption: (n: number, heading?: string | null) => (n === 0 ? "1. bölümden önce" : heading ? `${n} \u00b7 ${heading}` : `${n}`),
  forced: "Seride şu an okuduğun kitaptan daha ileride.",
  filled: (parts: { title: string; state: "finished" | "reading" | "not_started" }[]) => {
    const by = (s: "finished" | "not_started") => parts.filter((p) => p.state === s).map((p) => p.title);
    const said = [by("finished").length ? `${listOf(by("finished"))} bitti` : "",
      by("not_started").length ? `${listOf(by("not_started"))} başlanmadı` : ""].filter(Boolean);
    return `Seri sırasına göre ayrıca işaretlendi: ${said.join("; ")}.`;
  },
  // The line under the list: what LORE uses.
  lead: "LORE yalnızca okuduğun yere kadar olan metni kullanır.",
  stopAt: (places: { chapter: number; title: string }[]) =>
    `Cevaplar, grafik ve profiller şurada durur: ${listOf(places.map((p) => (p.chapter === 0 ? `${p.title} (başlangıç)` : `${p.title} (${p.chapter}. bölüm)`)))}.`,
  leaveOut: (titles: string[]) => `Cevaplar, grafik ve profiller bunları dışarıda bırakır: ${listOf(titles)}.`,
  usesAll: "LORE bu kitapların tamamını kullanıyor.",
  usesNone: "Bir kitaba başlayana kadar hiçbir metin kullanılmaz.",
  // The top-bar control.
  chapterBadge: (n: number, title: string) => (n === 0 ? `Başlangıç \u00b7 ${title}` : `Böl. ${n} \u00b7 ${title}`),
  more: (k: number) => `+${k}`,
  allRead: "Hepsi okundu",
  someRead: (finished: number, total: number) => `${finished} / ${total} okundu`,
  buttonLabel: (summary: string) => `Okuma ilerlemesi: ${summary}`,
  chapterName: (n: number, heading: string | null) => (heading ? `Böl. ${n} \u00b7 ${heading}` : `Böl. ${n}`),
  // The ask box: one question with everything.
  spoilerToggle: "Bu soru için spoiler'ları göster",
  // An empty answer the reading position held back: the books further on answer it.
  ahead: "Kitapta bu sorunun cevabının geçtiği yere henüz gelmedin. Yine de görmek için “Bu soru için spoiler'ları göster” kutusunu işaretle.",
  spoilerOn: "Bu soru tüm kitabı (okuma ilerlemenin ötesini) kullanır. Sonrasında tekrar kaldığın yere döner.",
  noteLabel: "Okuma konumu notu",
  summaryHidden: "Özet tüm hikâyeyi kapsadığı için okuma konumu açıkken gizlendi. Aşağıda yalnızca okuduğun kısımdan bilgiler yer alıyor.",
  loading: "Yükleniyor\u2026",
  failed: "İlerlemen kaydedilemedi.",
  loadFailed: "İlerlemen yüklenemedi.",
  noBooks: "Bu dünyada henüz kitap yok.",
  // Asked before the chat or the graph shows anything of a book nothing was said about (components/ProgressChoice).
  askLabel: "Ne kadarını okudun?",
  askOne: (title: string) => `${title} kitabının ne kadarını okudun?`,
  askMany: (n: number) => `Bu ${n} kitabın ne kadarını okudun?`,
  askLead: "Böylece cevaplar ve bilgi ağı ilerideki sayfaları asla ele vermez.",
  askRead: "Yalnızca okuduğum kadar",
  askReadHint: (chapter: number) => `Şimdilik ${chapter}. bölüme kadar. LORE'da okudukça ilerler.`,
  askReadHintMany: "Burada açtığın kitaplarda kaldığın yere kadar. Diğerleri, başlayana kadar dışarıda kalır.",
  askReadNone: "Burada hiçbirine başlamadın; başlayana kadar dışarıda kalırlar.",
  askAll: "Kitabın tamamı", askAllMany: "Hepsi, tamamı",
  askAllHint: "Bitirdim ya da spoiler'ları sorun etmiyorum.",
  askLater: "Bunu üstteki çubuktan istediğin zaman değiştirebilirsin.",
  unsaid: "Henüz ayarlanmadı; LORE kitabın tamamını kullanır.",
};

export const WORLDS = {
  selectLabel: "Dünya", all: "Tüm dünyalar",
  legendLabel: "Dünyalar",
  nodeLabel: (name: string, world: string) => `${name} \u00b7 ${world}`,
  newWorld: "Yeni dünya\u2026", newWorldName: "Yeni dünya adı", newWorldAuto: "Kitaptan adlandırıldı",
  addWorldLabel: "Bu kitabın dünyası",
  addWorldHint: "Aynı dünyadaki kitaplar karakter ve mekânları paylaşır; farklı dünyalar birbirine karışmaz.",
 
  noBooksInWorld: "Bu dünyada henüz kitap yok.",
  ungrouped: "Dünyasız",
  series: (names: string[]) => `Seri: ${names.join(", ")}`,
  groupLabel: (name: string) => `Dünya: ${name}`,
  moveOpen: "Başka dünyaya taşı\u2026",
  moveOpenLabel: (title: string) => `${title} kitabını başka dünyaya taşı`,
  moveTargetLabel: (title: string) => `${title} kitabının taşınacağı dünya`,
  moveConfirm: (title: string, world: string, isNew: boolean) =>
    `“${title}” kitabı ${isNew ? "yeni oluşturulan " : ""}“${world}” dünyasına taşınsın mı? Kayıtlı okuma verisi kullanıldığı için yeni API isteği harcanmaz.`,
  moveConfirmButton: "Taşımayı onayla", moveCancel: "İptal",
  moveSame: "Bu kitap zaten bu dünyada.",
  moveFailed: "Taşıma başlatılamadı.",
  rename: "Yeniden adlandır", renameLabel: (name: string) => `${name} dünyasını yeniden adlandır`,
  renameInput: (name: string) => `${name} için yeni ad`,
  save: "Kaydet", cancel: "İptal",
  delete: "Sil", deleteLabel: (name: string) => `${name} dünyasını sil`,
  deleteConfirm: (name: string) => `Boş olan “${name}” dünyası silinsin mi?`,
  deleteOnlyEmpty: "Yalnızca boş bir dünya silinebilir. Önce kitaplarını taşı.",
  deleteConfirmButton: "Dünyayı sil", deleteFailed: "Dünya silinemedi.",
  changeFailed: "Değişiklik kaydedilemedi.",
};

// A step's time estimate, rounded on purpose ("~5 min", "~1 h"). null: nothing measured yet, so no invented precision.
function duration(seconds: number | null): string {
  if (seconds == null) return "birkaç dakika";
  if (seconds < 60) return "bir dakikadan az";
  const min = seconds / 60;
  if (min < 10) return `~${Math.max(1, Math.round(min))} dk`;
  if (min < 55) return `~${Math.round(min / 5) * 5} dk`;
  const h = Math.round((seconds / 3600) * 2) / 2;
  return `~${h % 1 ? h.toFixed(1) : h.toFixed(0)} sa`;
}

// The loading mark's line (components/Loading).
export const LOADING = {
  app: "Kütüphanen açılıyor\u2026",
  book: "Kitap açılıyor\u2026",
  graph: "Grafik çiziliyor\u2026",
  slow: "Bu normalden uzun sürüyor. Hiçbir şey olmuyorsa sayfayı yenile.",
};

export const LIBRARY = {
  open: "Kitaplar", manage: "Kütüphaneyi yönet\u2026", title: "Kütüphane", close: "Kapat", loading: "Kütüphane yükleniyor…", empty: "Henüz kitap yok.",
  unreachable: "LORE sunucusuna ulaşılamıyor. Servisin çalıştığını kontrol et.",
  ready: "Hazır", paused: "Duraklatıldı", failed: "Hata", unprocessed: "Henüz işlenmedi", waitingToStart: "Başlamayı bekliyor",
  waitingWindow: (time: string) => `Gece ${time}'te başlayacak`,
  startNow: "Şimdi başlat", startNowHint: "Gece penceresini beklemeden bu kitabı hemen işle",
  startingNow: "Başlatılıyor\u2026", startNowFailed: "Şimdi başlatılamadı.",
  stage: (stage: string) => STAGE_LABEL[stage] ?? stage,
  // A running job's stage and the provider it runs on: "Reading passages · Claude".
  stageOn: (stage: string, provider: string) => `${STAGE_LABEL[stage] ?? stage} · ${provider}`,
  progress: (done: number, total: number) => `${done.toLocaleString("tr-TR")} / ${total.toLocaleString("tr-TR")}`,
  // A step that can't count its work yet (moving a book out of the graph, a load before it knows its mentions).
  slowStep: "Bu adım CPU üzerinde biraz zaman alabilir.",
  // The step list under a running book: "Step 4 of 6 · Writing entity profiles · ~50 min left".
  stepOf: (step: number, of: number, label: string, left: string | null) =>
    `Adım ${step}/${of} \u00b7 ${label}${left ? ` \u00b7 ${left}` : ""}`,
  stepsLabel: "Tüm adımlar",
  stepDone: "tamam",
  stepSkipped: "atlandı",
  stepCount: (done: number, total: number) => `${done.toLocaleString("tr-TR")} / ${total.toLocaleString("tr-TR")}`,
  duration,
  // The whole: the known part, and "plus a few minutes" when some step has no estimate. null: nothing known.
  left: (seconds: number | null, unknown: boolean) =>
    seconds == null ? null : `${duration(seconds)} kaldı${unknown ? " (+ birkaç dk)" : ""}`,
  progressLabel: (stage: string) => `${STAGE_LABEL[stage] ?? stage} ilerlemesi`,
  continuesAfter: (time: string, left: string) => `${time} sonrasında (${left} içinde) devam eder`,
  // The server resumes the book by itself: the reader need not come back to press Continue.
  resumesAfter: (time: string, left: string) =>
    `LORE ${time} sonrasında (${left} içinde) otomatik devam edecek.`,
  // A short pause (the provider could not be reached, or a per-minute limit): Continue may go now.
  resumesSoon: (left: string) => `LORE ${left} içinde otomatik devam edecek; hemen denemek için Devam Et'e basabilirsin.`,
  inHM: (mins: number) => `${Math.floor(mins / 60)} sa ${mins % 60} dk`,
  // Gemini's free tier, when today's requests won't cover the book: "About 2 h of work. Gemini's free daily limit runs
  // out about 600 parts in, so it should finish tomorrow around 10:00 (your time). LORE continues automatically."
  freeTier: (work: string | null, runsOutAt: number | null, finish: string) =>
    `${work ? `Yaklaşık ${work.replace(/^~/, "")} sürer. ` : ""}Ücretsiz Gemini günlük limiti `
    + `${runsOutAt !== null ? `yaklaşık ${runsOutAt.toLocaleString("tr-TR")}. parçada` : "bitmeden"} dolabilir; `
    + `tahmini bitiş: ${finish}. LORE otomatik devam eder.`,
  finishTomorrowAt: (time: string) => `yarın ${time} civarı`,
  finishTomorrow: (part: "morning" | "afternoon" | "evening") => `yarın ${{ morning: "sabah", afternoon: "öğleden sonra", evening: "akşam" }[part]}`,
  finishToday: (time: string) => `bugün ${time} civarı`,
  finishInDays: (days: number) => `yaklaşık ${days} gün içinde`,
  roughGuess: " (tahmini)",
  // A server with the sample book: one click adds it, already processed, in a world of its own.
  sampleLead: "Nereden başlayacağını bilmiyor musun? Hemen keşfetmek için örnek kitap ekleyebilirsin.",
  addSample: "Örnek kitap ekle", addingSample: "Ekleniyor\u2026",
  sampleFailed: "Örnek kitap eklenemedi.",
  // The sample book, tagged in the Library so it is clear whose it is.
  sampleTag: "Örnek",
  sampleTagHint: "LORE'un keşfetmen için eklediği örnek kitap.",
  chipKey: "Duraklatıldı: yapay zeka anahtarını kontrol et",
  // A free classic's origin, linked to its page on gutenberg.org.
  gutenbergSource: "Kaynak: Project Gutenberg",
  gutenbergSourceLabel: (title: string) => `Project Gutenberg'de “${title}” (yeni sekmede açılır)`,
  continue: "Devam Et", retry: "Tekrar Dene", process: "İşle",
  action: (verb: string, title: string) => `${title}: ${verb}`,
  pausedDefault: "Günlük istek hakkı yenilenene kadar duraklatıldı.",
  pausedKey: "Duraklatıldı: yapay zeka API anahtarını kontrol et.",
  failedDefault: "İşleme başarısız oldu.",
  startFailed: "İşleme başlatılamadı.",
  // Deleting a book: confirmed first, refused while it is processed.
  deleteBook: "Kitabı sil",
  deleteBookLabel: (title: string) => `${title} kitabını sil`,
  deleteBookConfirm: (title: string) =>
    `“${title}” silinsin mi? Bu işlem geri alınamaz; geri getirmek için kitabı yeniden yükleyip işlemen gerekir.`,
  deleteBookConfirmButton: "Kitabı sil", deleteBookCancel: "İptal", deletingBook: "Siliniyor\u2026",
  deleteBookBusy: "İşlenmekte olan kitap silinemez.",
  deleteBookFailed: "Kitap silinemedi.",
  gemini: (used: number, limit: number, reserve: number, internals: boolean) =>
    `Bugünkü ${internals ? "Gemini istekleri" : "soru hakkı"}: ${used} / ${limit} kullanıldı \u00b7 ${reserve} tanesi soru-cevap için ayrıldı`,
  // Claude, OpenAI or a paid Gemini plan: tokens instead of the free tier's requests. `tokens` null: not counted (local).
  metered: (provider: string, tokens: number | null, usd: number | null, cap: number | null) =>
    tokens == null ? `${provider} \u00b7 kendi hesabından faturalandırılır`
      : `${provider} \u00b7 bugün: ${tokens.toLocaleString("tr-TR")} token`
        + (usd != null ? ` (yaklaşık $${usd > 0 && usd < 0.01 ? "0.01" : usd.toFixed(2)})` : "")
        + (cap ? ` \u00b7 günlük sınır ${cap.toLocaleString("tr-TR")}` : ""),
};

// The Library page: a full view with search, filters, grid and list, and actions on one book or several.
export const LIBPAGE = {
  title: "Kütüphane", region: "Kitapların",
  search: "Kitap ara", searchPlaceholder: "Başlık, yazar veya seri ara",
  add: "Kitap ekle",
  layout: "Düzen", grid: "Izgara", list: "Liste",
  filters: "Filtreler", filtersShow: (n: number) => (n ? `Filtreler (${n})` : "Filtreler"), filtersTitle: "Kitapları filtrele", done: "Sonuçları göster",
  clear: "Filtreleri temizle",
  count: (shown: number, total: number) => (shown === total ? (total === 1 ? "1 kitap" : `${total} kitap`) : `${total} kitaptan ${shown} tanesi`),
  world: "Dünya", allWorlds: "Tüm dünyalar", noWorld: "Dünyasız",
  reading: "Okuma", processingHeading: "İşleme", series: "Seri", author: "Yazar", any: "Tümü",
  readingStates: { not_started: "Başlanmadı", reading: "Okunuyor", finished: "Bitti" } as Record<string, string>,
  processingStates: { ready: "Hazır", processing: "İşleniyor", attention: "İlgi gerekiyor", not_processed: "İşlenmedi" } as Record<string, string>,
  sort: "Sırala",
  sorts: { recent: "Son okunan", added: "Son eklenen", title: "Başlık", author: "Yazar", series: "Seri sırası" } as Record<string, string>,
  // One book.
  seriesTag: (series: string, index: number | null) => (index != null ? `${series} #${index}` : series),
  chapter: (n: number, pct: number | null) => (pct != null ? `Böl. ${n} \u00b7 %${pct}` : `Böl. ${n}`),
  readingStart: "Başlanmadı",
  finished: "Bitti",
  coverLabel: (title: string) => `${title} kapağı`,
  select: (title: string) => `${title} kitabını seç`,
  menu: (title: string) => `${title} için işlemler`,
  read: "Oku", ask: "Bu kitap hakkında sor", graph: "Grafikte göster", move: "Başka dünyaya taşı\u2026", delete: "Sil\u2026",
  startNow: "Şimdi başlat", startNowHint: "Gece penceresini beklemeden bu kitabı hemen işle",
  queued: "Kendinden önceki kitabı bekliyor", processingNow: "İşleniyor",
  // Worlds, in the side column.
  worlds: "Dünyalar", worldList: "Dünyaya göre filtrele", newWorld: "Yeni dünya", newWorldName: "Yeni dünyanın adı", create: "Oluştur",
  worldMenu: (name: string) => `Dünyayı yönet: ${name}`,
  worldRefused: "Dünya değiştirilemedi.",
  // Choosing several.
  selectMode: "Seç", selectDone: "Tamam", selectAll: "Tümünü seç", selectNone: "Seçimi temizle",
  selected: (n: number) => (n === 1 ? "1 kitap seçildi" : `${n} kitap seçildi`),
  bulk: "Seçili kitaplar için işlemler",
  moveSelected: "Başka dünyaya taşı\u2026", processSelected: "İşle", deleteSelected: "Sil\u2026",
  // The move form (one book or several).
  moveTitle: (n: number, title: string) => (n === 1 ? `“${title}” kitabını taşı` : `${n} kitabı taşı`),
  moveConfirm: (n: number, title: string, world: string, isNew: boolean) =>
    `${n === 1 ? `“${title}” kitabı` : `${n} kitap`} ${isNew ? "yeni oluşturulan " : ""}“${world}” dünyasına taşınsın mı? `
    + `Kayıtlı okuma verisi kullanılarak ağdan çıkarılıp o dünyaya yüklenir; yeni çıkarım isteği harcanmaz. `
    + `Taşıma sürerken ${n === 1 ? "bu kitapla ilgili" : "bu kitaplarla ilgili"} sorular bekler.`,
  moveCount: (n: number) => (n === 1 ? "1 kitap" : `${n} kitap`),
  // Deleting.
  deleteTitle: (n: number) => (n === 1 ? "Bu kitap silinsin mi?" : `${n} kitap silinsin mi?`),
  deleteMany: "Bu işlem geri alınamaz. Geri getirmek için kitapları yeniden yükleyip işlemen gerekir.",
  deleteSkipped: (n: number) => (n === 1 ? "1 kitap işleniyor ve henüz silinemez." : `${n} kitap işleniyor ve henüz silinemez.`),
  deleteButton: (n: number) => (n === 1 ? "Kitabı sil" : `${n} kitabı sil`),
  deleting: "Siliniyor\u2026", cancel: "İptal",
  // What happened to a set of books.
  moved: (n: number) => (n === 1 ? "1 kitap taşınıyor." : `${n} kitap taşınıyor.`),
  processed: (n: number) => (n === 1 ? "1 kitap işleniyor." : `${n} kitap sırayla işleniyor.`),
  deletedMany: (n: number) => (n === 1 ? "1 kitap silindi." : `${n} kitap silindi.`),
  someFailed: (n: number) => (n === 1 ? "1 kitap reddedildi:" : `${n} kitap reddedildi:`),
  // Empty states.
  emptyTitle: "Kütüphanen boş", emptyLead: "Burada okumak, hakkında soru sormak ve grafiğini keşfetmek için bir kitap ekle.",
  emptyFreeButton: "Ücretsiz klasiklere göz at",
  noMatchTitle: "Eşleşen kitap yok", noMatchLead: "Farklı bir arama dene veya filtreleri temizle.",
  worldEmpty: "Bu dünyada henüz kitap yok.",
  // Page chrome.
  sheetClose: "Filtreleri kapat",
};

// A graph link's label (graphView.ts): each relationship with its count, the rest as "+k", and both directions.
export const EDGE_LABEL = {
  one: (name: string, n: number) => (n > 1 ? `${name} ×${n}` : name),
  top: (named: string, rest: number) => named + (rest > 0 ? ` +${rest}` : ""),
  mutual: (name: string, there: number, back: number) => `${name} ×${there} · ×${back}`,
  ways: (there: string, back: string) => `${there} / ${back}`,
};

// Why an answer came back empty (the answer's `empty_reason`): one plain sentence, ending in the command that shows more.
const DIAGNOSE = "Ayrıntılar için `lore diagnose \"<soru>\"` komutunu çalıştır.";
export function emptyReasonText(r: EmptyReason): string {
  const score = (n?: number | null) => (n == null ? "?" : n.toFixed(2));
  const why: Record<string, string> = {
    below_floor: `Kitaplarında LORE'un alaka eşiğini aşan hiçbir şey yok (en iyi ${score(r.best)}, eşik ${score(r.floor)}).`,
    no_passages: "Kapsamdaki kitaplar için dizinlenmiş pasaj yok; aranacak bir şey yoktu.",
    no_entities: "Kapsamdaki kitapların grafikte hiç varlığı yok; başlanacak bir yer yoktu. Çıkarım modeli bir şey üretmemiş olabilir.",
    not_linked: "Pasajlar bulundu ama hiçbiri grafikteki bir karakter, mekân veya nesneye bağlanmıyor.",
    reading_position: "Soruna yakın her şey okuma konumunun ötesinde.",
    no_claims: `Pasajlar bulundu ama model${r.model ? ` (${r.model})` : ""} bunlardan bir cevap yazmadı.`,
  };
  return `${why[r.kind] ?? UI.refusal} ${DIAGNOSE}`;
}

export const UI = {
  askPlaceholder: "Kitapların hakkında soru sor…",
  ask: "Sor",
  // While an answer streams the Ask button is Stop (Esc in the ask box does the same).
  stop: "Durdur",
  stopHint: "Cevabı durdur (Esc)",
  // The answer has all arrived but is still being drawn: nothing left to stop, so the button shows it whole.
  showAnswer: "Cevabı göster",
  showAnswerHint: "Cevap hazır: tamamını göster (Esc)",
  stopped: "Durduruldu",
  stoppedNote: "Bu cevabı durdurdun. Devam etmek için tekrar sor.",
  noBooks: "Grafiğini görmek için en az bir kitap seç.",
  refusal: "Kitaplarda bunu cevaplamaya yetecek bilgi yok. Grafik LORE'un baktığı yerleri gösterir.",
  evidence: (n: number) => `Kanıt (${n} iddia)`,
  unanswered: "Bulunan pasajlar şunları cevaplamıyor:",
  readingNote: "Alıntılanan gerçeklerden çıkarılan bir yorum; kitapta doğrudan yazan bir ifade değil.",
  counterNote: "Alıntılanan gerçeklerden çıkarılan karşı görüş: bir yorum, doğrudan kitap ifadesi değil.",
  limitNote: "Bulunan pasajların netleştiremediği kısım.",
  // The label above a run of interpretive sentences (readings, the other side, and what the books leave open).
  kindLabel: { reading: "LORE'un yorumu", counter: "Diğer bakış açısı", limit: "Kitapların açık bıraktığı" },
  proseFallback: "Doğrulanan gerçekler gösteriliyor; yazılı cevap doğrulamadan geçemedi.",
  partial: (parts: string[]) => `Kitaplarda bulunamadı: ${parts.join("; ")}`,
  showingEdges: (shown: number, total: number) => `${total} ilişkiden ${shown} tanesi gösteriliyor`,
  graphIdle: "Kanıt grafiği",
  overviewStage: "Kütüphane özeti · en çok bağlantılı karakterler, mekânlar ve gruplar",
  overviewHint: "LORE'un taradığı grafik bölümünü görmek için bir soru sor.",
  emptyIntro: "Kitapların hakkında bir soru sor. LORE metinden alıntılarla cevaplar ve taradığı ilişki grafiğini gösterir.",
  examplesLabel: "Şunlardan birini dene",
  legendStart: "Başlangıç varlığı",
  legendPart: (n: number) => `Parça ${n}`,
  legendKinds: [["--k-character", "Karakter"], ["--k-place", "Mekân"], ["--k-faction", "Grup"], ["--k-object", "Nesne"],
    ["--k-concept", "Kavram"], ["--k-event", "Olay"], ["--k-other", "Diğer"]] as const,
  legendCited: "Alıntılı",
  fitGraph: "Ekrana sığdır",
  answeredIn: (seconds: number) => `${seconds.toFixed(1)} sn içinde cevaplandı · alıntılı ilişkiler vurgulu`,
  ingestHint: "LORE'un çalıştığı makinede terminalde çalıştır:",
  ingestWorldNote: "Komut yeni bir dünya oluşturmadan önce onay ister.",
  mcpNotRunning: "HTTP sunucusu çalışmıyor",
  mcpRunning: "HTTP sunucusu çalışıyor",
  wrongFileType: (name: string) => `${name} bir EPUB veya PDF değil. .epub veya .pdf dosyası seç.`,
};

// Adding a book in the browser (AddBookDialog, web/src/upload.ts).
// How to get a Gemini key: a collapsed guide wherever a Gemini key is asked for (onboarding, Settings, self-host admin).
export const GEMINI_GUIDE = {
  toggle: "Ücretsiz Gemini anahtarını nasıl alırım?",
  url: "https://aistudio.google.com/apikey",
  stepsLabel: "Gemini anahtarı almak",
  open: "Google AI Studio\u2019nun API anahtarları sayfasını aç",
  openRest: " ve herhangi bir Google hesabıyla giriş yap.",
  newTab: "(yeni sekmede açılır)",
  create: "Create API key düğmesine bas. Sorarsa Create API key in new project seç.",
  copy: "Anahtarı kopyala (AIza ile başlar).",
  paste: "Buraya yapıştır ve kaydet.",
  reassure: "Ücretsiz katman için kredi kartı gerekmez. Anahtarın şifreli saklanır, LORE yalnızca son dört karakterini"
    + " gösterir. Ücretsiz katman günde yaklaşık 1.000 isteğe izin verir; bu, günde kabaca bir romanı işlemeye yeter."
    + " LORE durur ve kendisi devam eder.",
  // A pasted value that doesn't look like one; a hint only, never a block.
  notAGeminiKey: "Bu bir Gemini anahtarına benzemiyor: anahtarlar \u201cAIza\u201d ile başlar. Anahtarın tamamını kopyaladığını kontrol et.",
};

/** The hint for a pasted value that doesn't look like a Gemini key, or null. */
export const geminiKeyHint = (value: string): string | null =>
  value.trim() !== "" && !value.trim().startsWith("AIza") ? GEMINI_GUIDE.notAGeminiKey : null;

export const UPLOAD = {
  title: "Kitap ekle",
  drop: "EPUB veya PDF dosyasını buraya bırak", dropOr: "veya dosya seçmek için dokun",
  limits: "EPUB veya PDF, en fazla 50 MB. Yalnızca sahip olduğun kitapları ekle.",
  chosen: (name: string, bytes: number) => `${name} \u00b7 ${formatSize(bytes)}`,
  upload: "Yükle", uploading: "Yükleniyor\u2026", checking: "Kitap kontrol ediliyor\u2026",
  cancel: "İptal", close: "Kapat", another: "Başka kitap ekle",
  progressLabel: "Yükleme ilerlemesi",
  progress: (loaded: number, total: number) => `${formatSize(loaded)} / ${formatSize(total)}`,
  intro: "LORE kitabı pasajlara ayırır, ardından karakterleri, mekânları ve ilişkileri çıkarır.",
  started: "İşleme başladı",
  waitingTitle: "Kitap eklendi",
  readNow: "Şimdi oku",
  next: {
    processing: "LORE kitabı şu an okuyor. İlerlemeyi Kütüphane'den izleyebilirsin.",
    queued: "Kitap sıraya alındı ve birazdan başlayacak. İlerlemeyi Kütüphane'den izleyebilirsin.",
    waitingWindow: (time: string) => `Kitap gece işleme kuyruğunda: gece ${time}'te başlayacak. Kütüphane'den "Şimdi başlat" ile hemen işleyebilirsin.`,
    busy: "Başka bir kitap işleniyor. O bitince Kütüphane'den bu kitap için Devam Et'e bas.",
    waiting: (time: string) => `Bugünkü günlük limit doldu. ${time} sonrasında Kütüphane'den devam eder.`,
    waitingCap: (time: string) => `Günlük token sınırına ulaşıldı. ${time} sonrasında Kütüphane'den devam eder.`,
  },
  // A book today's free Gemini requests won't cover: its size, and when it should be ready.
  bigBook: (parts: number, when: string, sample: boolean) =>
    `Bu büyük bir kitap (yaklaşık ${parts.toLocaleString("tr-TR")} parça). Ücretsiz Gemini katmanında tahmini bitiş: ${when};`
    + ` LORE kendisi devam eder${sample ? ", bu sırada örnek kitabı keşfedebilirsin" : ""}.`,
  addedTo: (title: string, world: string | null) => world ? `“${title}” kitabı “${world}” dünyasına eklendi.` : `“${title}” kütüphanene eklendi.`,
  openLibrary: "Kütüphanede aç",
  startFailed: "İşleme başlatılamadı. Kütüphane'den Devam Et'e bas.",
  terminal: "Veya terminalden ekle",
  tooBig: (name: string) => `${name} dosyası 50 MB'dan büyük.`,
};

// The Add book dialog's "Free classics" tab: public-domain books from Project Gutenberg (lore.gutenberg).
export const CLASSICS = {
  tabsLabel: "Kitap kaynağı",
  tabFile: "Dosyan", tabClassics: "Ücretsiz klasikler",
  intro: "Project Gutenberg'den ücretsiz, telifsiz klasikler.",
  searchLabel: "Ücretsiz klasiklerde başlık veya yazar ara",
  searchPlaceholder: "Başlık veya yazar, ör. Frankenstein",
  search: "Ara", searching: "Aranıyor\u2026",
  languageLabel: "Dil", anyLanguage: "Herhangi bir dil",
  worldLabel: "Eklenen kitabın dünyası",
  worldPerBook: "Kitabın adıyla yeni bir dünya",
  results: (n: number) => `${n} kitap bulundu`,
  noResults: "Eşleşen klasik bulunamadı. Daha az kelimeyle dene.",
  preparing: "Klasikler kataloğu hazırlanıyor. 1–2 dakika sonra tekrar dene.",
  unavailable: "Project Gutenberg kataloğuna şu an ulaşılamıyor.",
  failed: "Arama tamamlanamadı. Tekrar dene.",
  add: "Ekle", adding: "Ekleniyor\u2026",
  addLabel: (title: string) => `“${title}” kitabını kütüphanene ekle`,
  fetching: (title: string) => `“${title}” Project Gutenberg'den indiriliyor ve kontrol ediliyor\u2026`,
  // A slow mirror can take minutes: the bytes so far, of the total when the mirror says it.
  received: (received: string, total: string | null) =>
    total ? `${received} / ${total} indirildi` : `${received} indirildi`,
  fetchLabel: "İndirme ilerlemesi",
  checking: "İndirildi. Kitap kontrol ediliyor\u2026",
  source: "Kaynak: Project Gutenberg",
  sourceLabel: (title: string) => `Project Gutenberg'de “${title}” (yeni sekmede açılır)`,
  byline: (authors: string[], language: string) => [authors.join(", "), language].filter(Boolean).join(" \u00b7 "),
  unknownAuthor: "Bilinmeyen yazar",
  note: "LORE kitabı Project Gutenberg'de yayımlandığı hâliyle saklar.",
};

// The Add book dialog's BookOrbit tab: books from the configured OPDS catalogue (lore.opds).
export const OPDS = {
  tab: "BookOrbit",
  intro: "BookOrbit kitaplığındaki EPUB kitaplar.",
  unconfigured: "BookOrbit bu sunucuda ayarlı değil.",
  searchLabel: "BookOrbit kitaplığında ara",
  searchPlaceholder: "Başlık, yazar veya seri",
  search: "Ara", searching: "Aranıyor\u2026",
  loading: "Katalog yükleniyor\u2026",
  empty: "Bu katalogda gösterilecek kitap yok.",
  noResults: "Eşleşen kitap bulunamadı. Daha az kelimeyle dene.",
  failed: "BookOrbit kataloğuna ulaşılamadı. Tekrar dene.",
  unauthorized: "BookOrbit girişi reddedildi. Sunucu ayarlarını kontrol et.",
  open: "Aç",
  add: "Ekle", adding: "Ekleniyor\u2026",
  addLabel: (title: string) => `“${title}” kitabını kütüphanene ekle`,
  openLabel: (title: string) => `“${title}” bölümünü aç`,
  byline: (authors: string[]) => authors.join(", "),
  unknownAuthor: "Bilinmeyen yazar",
  back: "Kataloğa dön",
  results: (n: number) => `${n} kayıt`,
  worldLabel: "Eklenen kitabın dünyası",
  worldPerBook: "Kitabın adıyla yeni bir dünya",
  note: "LORE kitabı BookOrbit'teki özgün EPUB dosyası olarak saklar.",
};

const UPLOAD_ERRORS: Record<string, string> = {
  too_large: "Dosya 50 MB'dan büyük.",
  not_a_book: "Bu dosya okunabilir bir EPUB veya PDF değil. Metin içermeyen taranmış PDF'ler okunamaz.",
  unsafe_file: "Dosya yapısı güvenli görünmediği için reddedildi. Başka bir kopya dene.",
  encrypted: "Bu kitap şifreli veya DRM korumalı. Korumasız bir kopya yükle.",
  too_complex: "Bu kitap güvenli işlemek için çok büyük veya karmaşık.",
  too_many_pages: "Bu PDF'te işlenemeyecek kadar fazla sayfa var.",
  too_many_books: "Kütüphanen dolu. Yeni kitap eklemeden önce bir kitap sil.",
  too_many_books_no_key: "Kütüphanen dolu. Daha fazla kitap için Ayarlar'dan bir yapay zeka anahtarı ekle veya LORE'u kendin barındır.",
  library_full: "Kütüphanenin depolama alanı dolu. Yeni kitap eklemeden önce bir kitap sil veya LORE'u kendin barındır.",
  daily_limit: "Bugünkü kitap ekleme sınırına ulaştın. Yarın tekrar dene.",
  rate_limited: "Kısa sürede çok fazla yükleme yaptın. Biraz bekleyip tekrar dene.",
  already_added: "Bu kitap zaten kütüphanende mevcut.",
  busy: "Başka bir yükleme devam ediyor. Bitmesini bekle.",
  key_invalid: "Yapay zeka sağlayıcın API anahtarını reddetti. Ayarlar'dan yenile.",
  bad_upload: "Yükleme tam ulaşmadı. Tekrar dene.",
  unknown_world: "Bu dünya artık yok. Başka bir dünya seç.",
  invalid_world: "Bu dünya adı kullanılamaz. Başka bir ad dene.",
  unreachable: "LORE sunucusuna ulaşılamıyor. Bağlantını kontrol et.",
  forbidden: "Bu sayfadan yükleme izni yok. Sayfayı yenileyip tekrar dene.",
  unauthorized: "Oturumun sona erdi. Tekrar giriş yap.",
  aborted: "Yükleme iptal edildi.",
  // Free classics (POST /api/classics/add).
  not_in_catalogue: "Bu kitap ücretsiz klasikler kataloğunda yok.",
  not_on_mirror: "Bu kitabın EPUB sürümü bulunamadı.",
  mirror_unavailable: "Project Gutenberg sunucusu yanıt vermedi. Biraz sonra dene.",
  catalogue_preparing: "Katalog hâlâ hazırlanıyor. 1–2 dakika sonra dene.",
  opds_unavailable: "BookOrbit yanıt vermedi. Biraz sonra dene.",
  opds_unauthorized: "BookOrbit girişi reddedildi. Sunucu ayarlarını kontrol et.",
  opds_forbidden: "Bu BookOrbit adresi kullanılamaz.",
  opds_bad_feed: "BookOrbit kataloğu okunamadı.",
};

export function uploadError(error: ApiError): string {
  return UPLOAD_ERRORS[error.code] ?? "Yükleme tamamlanamadı. Tekrar dene.";
}

function formatSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Example questions for the empty chat, filled with the library's most-connected entities (see examples.ts).
export const EXAMPLES = {
  connected: (a: string, b: string) => `${a} ile ${b} arasındaki bağlantı nedir?`,
  about: (a: string) => `${a} hakkında bilgi ver`,
  place: (p: string) => `${p} mekanında neler oluyor?`,
  group: (g: string) => `${g} hikâyede nasıl bir rol oynuyor?`,
};

// The graph explorer: the graph pane's modes, the entity and edge panels, search, paths and filters.
const pretty = prettyPredicate;
/** The predicate a reader sees: an "uncategorized" edge shows its own extracted verb ("resembles"). */
export const shownPredicate = (predicate: string, raw?: string | null) =>
  predicate === "UNCATEGORIZED" && raw ? raw : predicate;
export const EXPLORE = {
  modeLabel: "Grafik görünümü", modeAnswer: "Bu cevap", modeLibrary: "Kütüphane",
  panelLabel: "Varlık", edgeLabel: "İlişki", close: "Kapat", back: "Geri",
  expand: "Komşuları genişlet", expanding: "Genişletiliyor\u2026", expandFailed: "Komşular yüklenemedi.",
  loading: "Yükleniyor\u2026", failed: "Yüklenemedi.",
  tabsLabel: "Varlık ayrıntıları",
  tabs: { profile: "Profil", timeline: "Kronoloji", relations: "İlişkiler", ask: "Sor" },
  startingEntity: "başlangıç varlığı",
  // Profile
  noProfile: "Bu varlık için henüz profil yok.",
  noProfileHint: "Bunun yerine grafikte bulunan gerçekler gösteriliyor.",
  rawFactsTitle: "Grafikteki gerçekler",
  noFacts: "Bu varlık için kayıtlı gerçek yok.",
  counts: (c: { beats: number; relations: number; chapters: number }) =>
    [`${c.beats} olay`, `${c.relations} bağlantı`, `${c.chapters} bölüm`].join(" \u00b7 "),
  aspect: aspectLabel,
  // Passages (quote chips)
  chip: (book: string, chapter: number | null) => (chapter == null ? book : `${book} böl.${chapter}`),
  chipLabel: (book: string, chapter: number | null) => `${book}${chapter == null ? "" : `, ${chapter}. bölüm`} pasajını aç`,
  passageLoading: "Pasaj yükleniyor\u2026", passageFailed: "Pasaj yüklenemedi.",
  passageSource: (title: string | null, chapter: number | null) => `${title ?? "Kitap"}${chapter == null ? "" : ` \u00b7 ${chapter}. bölüm`}`,
  // Timeline
  noBeats: "Bu varlık için kayıtlı olay yok.",
  chapter: (n: number) => `Bölüm ${n}`,
  beatKind: (kind: string) => kind.charAt(0).toUpperCase() + kind.slice(1).replace(/_/g, " "),
  withOthers: "Birlikte",
  openEntity: (name: string) => `${name} profilini aç`,
  // Relationships
  noRelations: "Bu varlık için kayıtlı ilişki yok.",
  predicateLabel: (p: { predicate: string; count: number; direction: "out" | "in" }) =>
    `${p.direction === "in" ? "\u2190 " : ""}${pretty(p.predicate)}${p.count > 1 ? ` \u00d7${p.count}` : ""}${p.direction === "out" ? " \u2192" : ""}`,
  chapterSpan: (a: string, b: string) => (a === b ? a : `${a} \u2013 ${b}`),
  showEdge: (a: string, b: string) => `${a} ile ${b} arasındaki bağı göster`,
  // Ask
  askIntro: "Bu varlık hakkında LORE'a sor. Her soru kitaplardan alıntıyla cevaplanır.",
  askCost: "Yapay zeka sağlayıcını kullanır: ücretsiz Gemini hakkından veya ücretli plandan.",
  askCostDeep: "Derin analiz birkaç düzine istek harcayabilir.",
  askBusy: "LORE önceki soruyu hâlâ cevaplıyor.",
  deepDive: (name: string) => `${name} hakkında derin analiz`,
  change: (name: string) => `${name} hikâye boyunca nasıl değişiyor?`,
  role: (name: string) => `${name} nasıl bir rol oynuyor?`,
  relationship: (a: string, b: string) => `${a} ile ${b} arasındaki ilişki nasıl gelişiyor?`,
  // Edge view
  edgeBetween: (a: string, b: string) => `${a} ve ${b}`,
  noEdges: "Bu ikisi arasında kayıtlı ilişki yok.",
  edgeStatement: (subject: string, predicate: string, object: string, raw?: string | null) =>
    `${subject} ${pretty(shownPredicate(predicate, raw))} ${object}`,
  // Search
  searchLabel: "Varlık ara", searchPlaceholder: "Varlık ara\u2026", searchResults: "Eşleşen varlıklar",
  noMatches: "Eşleşen varlık bulunamadı.", searching: "Aranıyor\u2026",
  matchedAlias: (alias: string) => `diğer adı: ${alias}`,
  // Connect
  connect: "Bağ bul\u2026", connectLabel: "Bu varlığı başkasıyla bağla", connectPick: "İkinci varlığı ara",
  connectCancel: "İptal", connecting: "Bağlantı aranıyor\u2026",
  pathTitle: (from: string, to: string) => `${from} → ${to}`,
  pathHops: (n: number) => `${n} adım`,
  pathNone: (from: string, to: string) => `${from} ile ${to} arasında 4 adım içinde bağlantı bulunamadı.`,
  pathTimedOut: "Arama çok uzun sürdü. Daha yakın iki kişi dene.",
  pathFailed: "Bağlantı aranamadı.",
  pathSame: "Aynı varlığı seçtin.",
  clearPath: "Yolu temizle", pathLabel: "Bağlantı",
  hop: (n: number) => `Adım ${n}`,
  // Filters
  filters: "Filtreler", filtersLabel: "Grafik filtreleri", kindsLabel: "Türleri göster", booksLabel: "Kitapları göster",
  filtersActive: (n: number) => `Filtreler (${n} gizli)`,
  resetFilters: "Hepsini göster",
  kindLabel: { Character: "Karakter", Place: "Mekân", Faction: "Grup", Object: "Nesne", Concept: "Kavram", Event: "Olay" } as Record<string, string>,
  filteredOut: (nodes: number) => `${nodes} varlık filtreyle gizlendi`,
  // The "uncategorized" relationships (the extractor's catch-all), hidden unless this chip is pressed.
  linksLabel: "Bağları göster", uncategorized: "Kategorisiz",
  uncategorizedHint: (n: number) => `Adlandırılamayan ${n} ilişki`,
  // A big answer's graph: focused on what the answer cites, or everything its search found.
  focusLabel: "Grafik detayı",
  focused: "Odaklı",
  showAll: (total: number) => `Tümünü göster (${total})`,
  focusAgain: (shown: number) => `Odaklan (${shown})`,
  focusedHint: (shown: number, total: number) => `Cevabın dayandığı ${shown} / ${total} varlık gösteriliyor`,
  fullHint: "Aramanın bulduğu her şey gösteriliyor",
  // A section picked in the answer's contents (or scrolled to): its part of the graph stands out.
  sectionShown: (heading: string) => `Bölüm: ${heading}`,
};

// The history sidebar: earlier questions, grouped by when they were asked.
export const HISTORY = {
  title: "Geçmiş", open: "Geçmiş", back: "Sohbete dön",
  newQuestion: "Yeni sohbet", newQuestionHint: "Yeni sohbet başlat: cevabı temizle ve soru kutusuna odaklan.",
  search: "Geçmişte ara", searchPlaceholder: "Sorularda ara\u2026",
  groups: { today: "Bugün", yesterday: "Dün", week: "Bu hafta", earlier: "Daha önce" },
  empty: "Sorduğun sorular burada listelenir.",
  noMatch: (q: string) => `“${q}” ile eşleşen soru yok.`,
  yesterday: "Dün",
  deep: "Derin analiz",
  quickHint: (mac: boolean) => (mac ? "\u2318K" : "Ctrl K"), quickHintLabel: (mac: boolean) => `Hızlı geçiş: ${mac ? "Command K" : "Ctrl K"}`,
  allWorlds: "Tüm dünyalar",
  delete: (q: string) => `Sil: ${q}`, deleteShort: "\u00d7",
  clear: "Geçmişi temizle",
  clearConfirm: (n: number) => `Kayıtlı ${n} sorunun tümü silinsin mi? Geri alınamaz.`,
  clearConfirmLabel: "Geçmişi temizlemeyi onayla", clearYes: "Temizle", clearNo: "Vazgeç",
  entries: "Önceki sorular",
  // Server-side history (release step 4): the one-time import of chats saved only in this browser.
  importOffer: (n: number) => `Bu tarayıcıdaki ${n} kayıtlı sohbeti içe aktar`,
  importYes: "İçe aktar",
  importNo: "Şimdi değil",
};

// A chat: its earlier questions and answers stacked above the latest, and follow-ups asked in it.
export const CHAT = {
  followupPlaceholder: "Devam sorusu sor\u2026",
  newChat: "Yeni sohbet",
  newChatHint: "Yeni konuşma başlat: sonraki soru bunun devamı olmaz.",
  understoodAs: "Anlaşılan soru:",
  showEarlier: (n: number) => `Önceki ${n} soruyu göster`,
  expand: (q: string) => `Cevabı göster: ${q}`,
  collapse: (q: string) => `Cevabı gizle: ${q}`,
  earlierLabel: "Bu sohbette daha önce",
  noAnswer: "Bu soru için kayıtlı cevap yok.",
};

// The Ctrl+K quick switcher: jump back to a past question, or ask a new one.
export const QUICK = {
  title: "Hızlı geçiş", search: "Geçmiş sorularda ara veya yeni soru yaz", placeholder: "Ara veya sor\u2026",
  list: "Eşleşen sorular", ask: (q: string) => `Sor: ${q}`, empty: "Eşleşen eski soru yok.",
};

function until(resetsAt: string | undefined, now: Date): string {
  if (!resetsAt) return "";
  const mins = Math.max(0, Math.round((new Date(resetsAt).getTime() - now.getTime()) / 60000));
  return ` (yaklaşık ${Math.floor(mins / 60)} sa ${mins % 60} dk içinde)`;
}

export function errorMessage(error: ApiError, ctx: { showInternals: boolean; resetsAt?: string; now?: Date }): Msg {
  const i = ctx.showInternals;
  switch (error.code) {
    case "budget_exhausted":
      return { text: `Bugünün ${i ? "Gemini istekleri" : "soru hakkı"} tükendi. `
        + `${i ? "Pasifik saatiyle gece yarısı" : "Pasifik saatiyle gece yarısı"} yenilenir${until(ctx.resetsAt, ctx.now ?? new Date())}.`, settings: "usage" };
    case "upstream_unavailable":
      return { text: `${i ? "Gemini" : "Cevap hizmeti"} şu an meşgul. Bir dakika sonra tekrar dene.`, retry: true };
    case "search_unavailable":
      // The embedding model LORE searches with. On the reader's own computer the server's message says what to do.
      if (isSelfhost()) return { text: "LORE'un araması çalışmıyor. Sunucuda gömme sunucusunun (Ollama veya sağlayıcın) ayakta olduğunu kontrol et; neyin yanlış olduğunu bu komut gösterir:", command: DIAGNOSE_COMMAND, retry: true };
      return { text: i && error.message ? error.message : "LORE'un araması şu an çalışmıyor. Birkaç dakika sonra tekrar dene.", retry: true };
    case "busy":
      return { text: "LORE önceki soruyu hâlâ cevaplıyor." };
    case "interrupted":
      return { text: "Cevap tamamlanmadan bağlantı koptu.", retry: true };
    case "unreachable":
      return { text: i ? "LORE sunucusuna ulaşılamıyor. `lore ui` sürecinin çalıştığını kontrol et." : "LORE sunucusuna şu an ulaşılamıyor. Bağlantını kontrol edip tekrar dene.", retry: true };
    case "forbidden":
      return { text: i ? "Bu sayfanın LORE ile konuşmasına izin yok. Sayfayı lore ui'nin yazdırdığı adresten aç." : "Buna izin yok. Sayfayı yenileyip tekrar dene." };
    case "rate_limited":
      return { text: error.message || "Çok fazla istek. Biraz bekleyip tekrar dene.", retry: true };
    case "no_graph":
      // Also what a graph that exists but is locked or damaged answers: whoever runs the server sees why.
      return { text: i && /could not be opened/i.test(error.message) ? error.message
        : "Bunu sorduğunda henüz cevaplanacak bir şey yoktu. Kitabın işlendikten sonra tekrar sor.", retry: true };
    case "bad_request":
      return { text: error.message || "Soru gönderilemedi. Sorular 1 ile 2.000 karakter arasında olmalı." };
    case "key_required":
      return { text: "Soru sormak için yapay zeka sağlayıcını bağla.", settings: "providers" };
    case "key_invalid":
      return { text: "Yapay zeka sağlayıcın API anahtarını reddetti. Devam etmek için değiştir.", settings: "providers" };
    case "model_refused":
      return { text: "Yapay zeka modeli bunu cevaplamayı reddetti. Başka bir şekilde sormayı dene." };
    case "too_large":
      return { text: "Bu cevap geçmişte tutulamayacak kadar büyük." };
    case "chat_not_found":
      return { text: "Bu sohbet artık geçmişinde yok. Tekrar sormak için yeni bir sohbet başlat." };
    case "not_resumable":
      return { text: error.message || "Bu kitap şu an devam ettirilemiyor." };
    default: {
      // A friendly server error quotes its reference already; otherwise add it when there is one.
      const text = error.message || "Bir şeyler ters gitti.";
      return { text: text.includes("Reference:") || text.includes("Başvuru no:") ? text : text + reference(error.request_id), retry: true };
    }
  }
}

// Theme picker (Settings, Appearance).
export const THEME = {
  system: "Sistem",
  systemHint: "Cihazını izler",
};

// Sign-in, the waitlist and the public pages (multi-user mode).
// "Did you mean …?" under email fields (emailSuggest.ts).
export const EMAIL_SUGGEST = {
  didYouMean: "Şunu mu demek istedin:",
  use: "Bunu kullan",
};

export const AUTH = {
  brand: "LORE",
  homeLabel: "LORE ana sayfa",
  signIn: "Giriş yap",
  requestInvite: "Davet iste",
  // The night brand panel beside every sign-in page (a phone shows only the logo and the first line).
  brandLine: "Kitaplarına her şeyi sor.",
  brandLineGlow: "Her cevap sayfayla doğrulanır.",
  graphBookOfLife: "Hayat Kitabı",
  signInTitle: "Kaldığın yerden devam et",
  signInLead: "Okumana kaldığın yerden devam etmek için giriş yap.",
  freeLine: "Ücretsizdir; okumak için yapay zeka anahtarı gerekmez.",
  invitedTitle: "Davet edildin",
  invited: "Hesabını oluşturmak için aşağıdaki yollardan biriyle giriş yap.",
  withGoogle: "Google ile devam et",
  withGithub: "GitHub ile devam et",
  or: "veya e-postayla devam et",
  emailLabel: "E-posta adresi",
  emailPlaceholder: "you@example.com",
  sendLink: "Bana giriş bağlantısı e-postala",
  sending: "Bağlantı gönderiliyor…",
  // The sent state. It reads the same whoever asks, so it never says whether an address has an account.
  checkInbox: "Gelen kutunu kontrol et",
  sentBefore: "Şu adrese giriş bağlantısı gönderdik: ",
  sentAfter: ". Bir saat içinde geçersiz olur.",
  sentHint: "Orada yok mu? Güncellemeler, promosyonlar ve spam klasörlerine bak. Davet edildiysen davet istediğin e-postayı kullan: bağlantı yalnızca hesabı veya daveti olan bir adrese gider.",
  // Added on an invite-only server, where some addresses are sent nothing.
  sentHintInvited: "Davet edildiysen davet istediğin e-postayı kullan: bağlantı yalnızca hesabı veya daveti olan bir adrese gider.",
  didntGet: "Gelmedi mi?",
  resendIn: (s: number) => `${s} sn sonra tekrar gönder`,
  resend: "Bağlantıyı tekrar gönder",
  resent: "Yeni bir bağlantı yolda.",
  differentEmail: "Farklı bir e-posta kullan",
  agreeBefore: "Devam ederek LORE'un ",
  agreeAnd: " ve ",
  agreeAfter: ".",
  termsLink: "Kullanım Koşulları",
  privacyLink: "Gizlilik Politikası",
  newHere: "LORE'da yeni misin?",
  emailMissing: "E-posta adresini gir.",
  invalidEmail: "Bu bir e-posta adresine benzemiyor.",
  rateLimited: "Çok fazla istek. Biraz sonra tekrar dene.",
  sendFailed: "İstek gönderilemedi. Bağlantını kontrol edip tekrar dene.",
  // The mail service refused the send; `others` names the sign-in providers on offer.
  mailFailed: (others: string[]) =>
    `Şu an e-postayı gönderemedik. Sonra tekrar dene${others.length ? ` veya ${others.join(" ya da ")} ile giriş yap` : ""}.`,
  errors: {
    oauth_failed: "Bu sağlayıcıyla giriş tamamlanamadı. Lütfen tekrar dene.",
    oauth_denied: "Giriş iptal edildi.",
    email_unverified: "Sağlayıcı bize doğrulanmış bir e-posta adresi vermedi; bu yüzden onu kullanamıyoruz.",
    link_invalid: "Bu giriş bağlantısı süresi dolmuş veya kullanılmış. Yeni bir bağlantı iste.",
    account_disabled: "Bu hesap etkin değil.",
  } as Record<string, string>,
  waitlistTitle: "Davet iste",
  waitlistLead: "LORE beta süresince yalnızca davetle kullanılabilir. E-postanı bırak; yer açılınca yazarız.",
  waitlistDone: "Listedesin",
  haveAccount: "Zaten davet edildin mi?",
  readingLabel: "Ne okuyorsun? (isteğe bağlı)",
  // Pressing the button is the consent: the line says plainly what it allows.
  consentLine: "Davetin hazır olduğunda sana bir kez e-posta göndereceğiz. Başka bir şey değil.",
  submit: "Davet iste",
  submitting: "Gönderiliyor…",
  thanks: "Teşekkürler. Sana yer açılınca e-posta göndereceğiz.",
  spamHint: "Davetin login@jrvn.site adresinden gelecek. LORE yeni olduğu için spam klasörüne düşebilir: gelen kutunda yoksa oraya bak ve \"Spam değil\" olarak işaretle.",
  signOut: "Çıkış yap",
  back: "Geri",
  privacy: "Gizlilik",
  terms: "Koşullar",
  notFound: "Bu adreste hiçbir şey yok.",
};

// Connecting an AI provider (multi-user mode): the onboarding screen ("Connect your AI provider") and the provider and
// usage panels the Settings popup shows. Prices are US dollars per million tokens, input / output.
export const PROVIDERS = {
  connectTitle: "Yapay zeka sağlayıcını bağla",
  replaceTitle: "Yapay zeka sağlayıcın için yeni anahtar gerekiyor",
  rejected: "Sağlayıcın kayıtlı anahtarını reddetti. Silinmiş ya da süresi dolmuş olabilir. Devam etmek için yenisini yapıştır; duraklayan kitapların anahtar çalışınca devam eder.",
  names: { gemini: "Gemini", anthropic: "Claude", openai: "OpenAI", openai_compatible: "Yerel model" } as Record<string, string>,
  makers: { gemini: "Google", anthropic: "Anthropic", openai: "OpenAI" } as Record<string, string>,
  getKey: { gemini: "Google AI Studio'dan ücretsiz anahtar al", anthropic: "Anahtar al: console.anthropic.com → API Keys",
    openai: "Anahtar al: platform.openai.com → API keys" } as Record<string, string>,
  getKeyUrl: { gemini: "https://aistudio.google.com/app/apikey", anthropic: "https://console.anthropic.com/settings/keys",
    openai: "https://platform.openai.com/api-keys" } as Record<string, string>,
  cost: { gemini: "Ücretsiz katman: günde yaklaşık 1.000 istek, Pasifik saatiyle gece yarısı yenilenir.",
    anthropic: "Sağlayıcı tarafından kendi hesabına faturalanır.", openai: "Sağlayıcı tarafından kendi hesabına faturalanır." } as Record<string, string>,
  fieldLabel: (name: string) => `${name} API anahtarı`,
  placeholder: "Anahtarını buraya yapıştır",
  save: "Kontrol et ve kaydet",
  checking: "Kontrol ediliyor…",
  errors: {
    key_format: "Bu, bu sağlayıcının anahtarına benzemiyor. Anahtarın tamamını kopyalayıp tekrar yapıştır.",
    key_invalid: "Sağlayıcı bu anahtarı kabul etmedi. Tamamını kopyaladığını kontrol et ya da yeni bir tane oluştur.",
    rate_limited: "Çok fazla deneme. Biraz bekleyip tekrar dene.",
    unreachable: "LORE'a şu an ulaşılamıyor. Bağlantını kontrol edip tekrar dene.",
    bad_request: "Bu seçim kaydedilemedi. Tekrar dene.",
  } as Record<string, string>,
  saveFailed: "Kaydedilemedi. Tekrar dene.",
  modelLabel: "Model",
  fastModelLabel: "Kısa adımlar için model (isteğe bağlı)",
  fastModelSame: "Yukarıdakiyle aynı",
  fastModelHint: "Arama, soru bölme ve cevap kontrolü daha ucuz bir modelde çalışabilir.",
  openaiSuggested: "Önerilen: anahtarının listelediği en ucuz genel model. Başkasını seçebilirsin.",
  claudeModels: [
    { id: "claude-sonnet-5-5", name: "Claude Sonnet 5.5", price: "milyon token başına $2 giriş · $10 çıkış" },
    { id: "claude-opus-5-5", name: "Claude Opus 5.5", price: "milyon token başına $4 giriş · $20 çıkış" },
    { id: "claude-haiku-5-5", name: "Claude Haiku 5.5", price: "milyon token başına $0,10 giriş · $0,50 çıkış" },
  ],
  priceHeading: "Fiyat",
  priceExplain: "“Giriş” LORE'un modele gönderdiği metindir (pasajlar ve sorun); “Çıkış” modelin yazdığı cevaptır. Bir milyon token yaklaşık 750.000 kelimedir.",
  novelEstimate: "Ölçüm değil, tahmin: tipik bir romanı (yaklaşık 100.000 kelime) işlemek kabaca 1,2 milyon token harcar; Sonnet 5.5'te yaklaşık $5, Opus 5.5'te $10, Haiku 5.5'te $0,30. Her soru çok daha azını harcar.",
  saved: "Anahtar kaydedildi.",
  startReading: "Okumaya başla",
  done: "Tamam",
  continue: "Devam",
  cancel: "İptal",
  // Settings: connected providers.
  section: "Yapay zeka sağlayıcıları",
  active: "Kullanımda",
  use: (name: string) => `${name} kullan`,
  endingIn: (last4: string) => `Sonu …${last4} ile biten anahtar`,
  needsReplacing: "Sağlayıcı bu anahtarı reddetti. Devam etmek için yenile.",
  unchecked: "Henüz doğrulanmadı: bir sonraki sorunda kontrol edilecek.",
  replace: "Anahtarı değiştir",
  remove: "Kaldır",
  removeConfirm: (name: string) => `${name} anahtarın kaldırılsın mı? Kullanımdaki buysa LORE bağlı başka bir sağlayıcıya geçer; yoksa sen yenisini ekleyene kadar durur.`,
  removeYes: "Anahtarı kaldır",
  addAnother: "Başka sağlayıcı ekle",
  // Gemini: the paid-plan switch and the hint.
  geminiPaid: "Ücretli Gemini planındayım",
  geminiPaidHelp: "LORE'un ücretsiz katman günlük sınırını kaldırır, yerine token kullanımını ve tahmini maliyeti gösterir. Kullanım için Google sana fatura keser.",
  geminiPaidCost: "Ücretli plan: kullanım için Google hesabına fatura keser. LORE günlük sınırı yok.",
  geminiPaidHint: "Anahtarın ücretli bir planda görünüyor. LORE'un günlük sınırını kaldırmak için 'Ücretli Gemini planındayım' seçeneğini aç.",
  dismiss: "Kapat",
};

// The two-step onboarding screen (KeyOnboarding): choose a provider, then add its key. Titles, errors, the model
// picker and the prices come from PROVIDERS above, so onboarding and Settings say the same things.
export const ONBOARD = {
  progressLabel: "İlerleme",
  stepOf: (n: number, total: number) => `${n}. adım / ${total}`,
  steps: ["Sağlayıcı seç", "Anahtarını ekle"],
  localSteps: ["Sağlayıcı seç", "Modeli ayarla"],
  chooseLead: "LORE, kitaplarından cevapları bir yapay zeka modeliyle ve senin kendi anahtarınla verir. Başlamak için birini seç.",
  chooseLeadLocal: "LORE, kitaplarından cevapları bir yapay zeka modeliyle verir: bulut için kendi anahtarın ya da bilgisayarında çalışan bir model.",
  chooseSettings: "Sağlayıcı seç",
  providersLabel: "Yapay zeka sağlayıcısı",
  localName: "Bilgisayarında",
  localTitle: "Bilgisayarındaki bir modeli kullan",
  advanced: "Gelişmiş",
  marks: { gemini: "G", anthropic: "C", openai: "O" } as Record<string, string>,
  pitch: { gemini: "Ücretsiz katman, günde yaklaşık 1.000 istek", anthropic: "En iyi cevaplar · Anthropic faturalar",
    openai: "OpenAI hesabını kullan", local: "Ollama, LM Studio, llama.cpp, vLLM. Hiçbir şey makineden çıkmaz" } as Record<string, string>,
  freeBadge: "Ücretsiz başla",
  continue: "Devam",
  changeProvider: "Sağlayıcıyı değiştir",
  anotherProvider: "Başka bir sağlayıcı seç",
  envKey: (env: string, name: string) => `${env} ortamında tanımlı; LORE bu ${name} anahtarını kullanıyor, buraya yapıştırılan bir anahtar yok sayılır.`,
  useProvider: (name: string) => `${name} kullan`,
  useSaved: "Bu bilgisayarda zaten kayıtlı anahtarı kullan",
  localFooter: "Anahtar bu bilgisayarda, ~/.config/lore içinde kalır. Sağlayıcıyı istediğin zaman Ayarlar'dan değiştirebilirsin.",
  keyTitle: (name: string) => `${name} anahtarını ekle`,
  keyLead: { gemini: "Google AI Studio'da ücretsiz bir anahtar oluştur, sonra aşağıya yapıştır.",
    anthropic: "Anthropic Console'da bir anahtar oluştur, sonra aşağıya yapıştır.",
    openai: "OpenAI platformunda bir anahtar oluştur, sonra aşağıya yapıştır." } as Record<string, string>,
  getKeyAt: { gemini: "Anahtarı aistudio.google.com adresinden al", anthropic: "Anahtarı console.anthropic.com adresinden al",
    openai: "Anahtarı platform.openai.com adresinden al" } as Record<string, string>,
  newTab: "(yeni sekmede açılır)",
  showKey: "Anahtarı göster", hideKey: "Anahtarı gizle",
  check: "Kontrol et ve devam et",
  connected: (name: string) => `${name} anahtarın çalışıyor.`,
  savedUnchecked: "Anahtar kaydedildi.",
  chooseHint: "Bunu istediğin zaman Ayarlar'dan değiştirebilirsin.",
  seePrices: "Fiyatları gör",
  geminiPrices: "Gemini'nin ücretsiz katmanı günde yaklaşık 1.000 isteğe izin verir, Pasifik saatiyle gece yarısı yenilenir. Ücretli Google planında kullanım için Google hesabına fatura keser.",
  openaiPrices: "OpenAI, seçtiğin modelin yayınlanmış fiyatlarıyla kendi hesabına fatura keser. Arama ve kontrol daha ucuz bir modelde çalışabilir.",
  footer: "Anahtarın şifrelenir ve yalnızca senin isteklerin için kullanılır. Sağlayıcıyı istediğin zaman Ayarlar'dan değiştirebilirsin.",
};

// Settings: what the user has used, and their own optional daily token cap (Claude and OpenAI).
export const USAGE = {
  section: "Kullanım",
  requestsToday: (used: number, limit: number) => `Bugünkü Gemini istekleri: ${used.toLocaleString("tr-TR")} / ~${limit.toLocaleString("tr-TR")}`,
  resets: "Ücretsiz günlük hak her gün Türkiye saatiyle 11:00'de (Pasifik gece yarısı) yenilenir.",
  tokens: (label: string, tokens: number) => `${label}: ${tokens.toLocaleString("tr-TR")} token`,
  today: "Bugün", month: "Bu ay",
  cost: (usd: number) => `yaklaşık $${usd > 0 && usd < 0.01 ? "0.01" : usd.toFixed(2)} (tahmini)`,
  capLabel: "Günlük token sınırı",
  capHint: "İsteğe bağlı. Bugünkü token bu sınıra ulaşınca sorular durur ve kitaplar ertesi günü bekler.",
  capOff: "Kapalı",
  capSave: "Sınırı kaydet",
  capClear: "Kapat",
  capReached: "Bugünkü token sınırına ulaşıldı.",
  capInvalid: "Tam sayı bir token değeri gir veya sınırı kapat.",
};

// Before a book is processed on a paid provider (Claude, OpenAI).
export const ESTIMATE = {
  text: (tokens: number, usd: number | null) =>
    `Bu kitabı işlemek yaklaşık ${(tokens / 1e6).toFixed(1)} milyon token harcar${usd != null ? `, kabaca $${usd.toFixed(2)}` : ""}; kendi hesabına faturalanır. Bu bir tahmindir, henüz hiçbir şey başlamadı.`,
  confirm: "İşle",
};

// The admin page.
export const ADMIN = {
  title: "Yönetim",
  forbidden: "Bu sayfa yöneticiler içindir.",
  loadFailed: "Yüklenemedi. Tekrar denemek için sayfayı yenile.",
  waitlist: "Bekleme listesi",
  noRequests: "Henüz istek yok.",
  columns: { email: "E-posta", reading: "Okuduğu", requested: "İstek tarihi", status: "Durum", actions: "" },
  status: { pending: "Bekliyor", invited: "Davet edildi", declined: "Reddedildi" } as Record<string, string>,
  approve: "Onayla",
  decline: "Reddet",
  approved: (email: string) => `${email} adresine davet gönderildi. Yeni bir alan adından gelen postalar sık sık spam'e düşer; ona orayı da kontrol etmesini söylemek isteyebilirsin.`,
  declined: (email: string) => `${email} reddedildi.`,
  actionFailed: "İşlem olmadı. Hiçbir şey değişmedi.",
  invites: "Davetler",
  invitesLead: "Doğrudan birine verebileceğin bir kod oluştur. Yalnızca bir kez gösterilir.",
  days: "Geçerlilik (gün)",
  createInvite: "Davet oluştur",
  inviteCode: "Davet kodu",
  inviteLink: "Giriş bağlantısı",
  copy: "Kopyala",
  copied: "Kopyalandı",
  users: "Kullanıcılar",
  userColumns: { email: "E-posta", name: "Ad", role: "Rol", status: "Durum", joined: "Katılım", key: "Yapay zeka anahtarı", today: "Bugünkü istekler", actions: "" },
  reports: "Bildirilen cevaplar",
  noReports: "Henüz bildirim yok.",
  reportColumns: { when: "Ne zaman", email: "E-posta", question: "Soru", note: "Not", status: "Durum", actions: "" },
  reportStatus: { open: "Açık", resolved: "Çözüldü" } as Record<string, string>,
  openTrace: "İzi aç",
  resolve: "Çözüldü say",
  traceGone: "Bu iz süresi dolduğu için silindi (izler 30 gün saklanır).",
  traceTitle: "İz",
  traceQuestion: "Soru",
  traceDecomposition: "Parçalama",
  traceCalls: (n: number) => `Model çağrıları (${n})`,
  traceAnswer: "Cevap",
  traceError: "Hata",
  tracePrompt: "İstem",
  traceReply: "Yanıt",
  traceClose: "İzi kapat",
  hasKey: "Kayıtlı", noKey: "Yok",
};

// The entity profile's introduction under a reading position (written only from what has been read).
export const PROFILE = {
  introLabel: "Şimdiye kadarki tanıtım",
  introHint: "Yalnızca şimdiye kadar okuduklarından yazıldı.",
};


// "Report this answer" under each answer (release step 4).
export const REPORT = {
  link: "Bu cevabı bildir",
  title: "Bu cevabı bildir",
  lead: "İstersen neyin yanlış olduğunu yazabilirsin. Bildirim, cevabın nasıl oluşturulduğunu görebilmemiz için bu sorunun kaydını içerir.",
  noteLabel: "Ne yanlıştı? (isteğe bağlı)",
  send: "Bildirimi gönder",
  sending: "Gönderiliyor…",
  cancel: "İptal",
  thanks: "Teşekkürler, bildirimin gönderildi.",
  failed: "Bildirim gönderilemedi. Lütfen tekrar dene.",
};

// Release step 6: the mailed sign-in link opens this page; only its button spends the link (mail scanners open links too).
export const SIGNIN_LINK = {
  title: "Girişe devam et",
  lead: "LORE'a girişi tamamlamak için düğmeye bas. Bağlantı bir kez çalışır.",
  why: "Bu tek tıklamayı istiyoruz ki bağlantıyı açan bir e-posta tarayıcısı onu senden önce kullanmasın.",
  button: "Girişe devam et",
  missing: "Bu giriş bağlantısı eksik. Yeni bir tane iste.",
  again: "Yeni bağlantı iste",
};

// The consent page an MCP client (claude.ai, Claude Desktop, Claude Code) sends the reader to (/oauth/consent).
export const CONSENT = {
  title: (name: string) => `${name} LORE kütüphaneni okumak istiyor`,
  titleUnnamed: "Bir uygulama LORE kütüphaneni okumak istiyor",
  lead: "İzin verirsen şunları yapabilir:",
  can: [
    "Kitaplarında arama yapabilir; içlerinde LORE'un bulduğu karakterleri, mekânları ve bağlantıları okuyabilir",
    "LORE'a soru sorabilir; bu senin kendi yapay zeka sağlayıcı anahtarını ve hakkını kullanır",
  ],
  cannot: "Kütüphaneni değiştiremez; hesabını, ayarlarını veya anahtarlarını göremez. Okuma konumun yine de geçerlidir.",
  back: (host: string) => `İzin verince ${host} adresine geri dönersin.`,
  allow: "İzin ver",
  allowing: "Bağlanıyor…",
  cancel: "İptal",
  later: "Bağlantıyı istediğin zaman Ayarlar'daki MCP bağlantısı bölümünden kesebilirsin.",
  loading: "İstek yükleniyor…",
  expired: "Bu bağlantı isteğinin süresi dolmuş veya geçersiz. Uygulamandan bağlanmayı yeniden başlat.",
  failed: "İşlem olmadı. Tekrar dene.",
};

// Release step 6: deleting one's own account (account menu) and the admin's user controls.
export const ACCOUNT_DELETE = {
  open: "Hesabımı sil",
  title: "Hesabını sil",
  lead: "Bu işlem kütüphaneni (kitaplar, grafik ve geçmiş), kayıtlı yapay zeka sağlayıcı anahtarlarını ve girişlerini siler. Geri alınamaz.",
  confirmLabel: (email: string) => `Onaylamak için ${email} yaz`,
  confirm: "Hesabımı kalıcı olarak sil",
  deleting: "Siliniyor…",
  cancel: "İptal",
  failed: "Hesap silinemedi. Lütfen tekrar dene.",
};

// The Settings popup: one dialog over the app (never a page), opened from the ⚙ button, the account menu, or a
// `#settings/<tab>` link. Every string the popup and its tabs show, except the provider and usage panels' own.
export const SETTINGS = {
  title: "Ayarlar",
  open: "Ayarlar",
  close: "Ayarları kapat",
  tabsLabel: "Ayar bölümleri",
  tabs: {
    account: "Hesap", providers: "Yapay Zeka", usage: "Kullanım", appearance: "Görünüm", reading: "Okuma",
    mcp: "MCP bağlantısı", data: "Verilerin", admin: "Yönetim",
  } as Record<string, string>,
  leads: {
    account: "Hesap ve oturum bilgilerin.",
    providers: "LORE'un kitapların ve soruların için kullandığı yapay zeka sağlayıcısı.",
    providersLocal: "LORE'un kitapların ve soruların için kullandığı model (sunucuda veya bulut API).",
    usage: "Bugün ve bu ay ne kadar kullandığın (ücretsiz Gemini: günde 1.000 istek).",
    appearance: "LORE'un bu cihazdaki görünümü.",
    reading: "LORE'un açılış ve cevaplama davranışları.",
    mcp: "LORE kütüphaneni Claude Desktop, Claude Code veya diğer MCP istemcilerinde kullan.",
    data: "Verilerini indir veya sil.",
    dataLocal: "Kütüphanen kendi sunucunda saklanıyor. Yedekleme bilgileri aşağıda.",
    admin: "Bekleme listesi, davetler, kullanıcılar ve bildirimler.",
  } as Record<string, string>,
  // Account
  name: "Ad", email: "E-posta", noName: "Ayarlanmadı",
  methods: "Giriş yöntemleri",
  methodNames: { google: "Google", github: "GitHub", email: "E-posta bağlantısı" } as Record<string, string>,
  linkedSince: (when: string) => `Bağlandı: ${when}`,
  justNow: "az önce",
  onDate: (date: string) => `${date} tarihinde`,
  emailAlways: (email: string) => `Her zaman ${email} adresine gönderilen bağlantıyla giriş yapabilirsin.`,
  connect: (name: string) => `${name} bağla`,
  connectHint: (email: string) => `${email} adresini kullanan hesapla giriş yap; bu hesaba o adres üzerinden bağlanır.`,
  devices: "Giriş yapılmış cihazlar",
  thisDevice: "Bu cihaz",
  lastActive: (when: string) => `Son etkinlik: ${when}`,
  signedInAt: (when: string) => `Giriş: ${when}`,
  revoke: "Çıkış yap",
  revokeLabel: (device: string) => `${device} cihazından çıkış yap`,
  revokeOthers: "Diğer cihazlardan çıkış yap",
  revokedOthers: (n: number) => (n === 1 ? "Başka 1 cihazdan çıkış yapıldı." : `Başka ${n} cihazdan çıkış yapıldı.`),
  onlyThisDevice: "Yalnızca bu cihazda giriş yapmışsın.",
  devicesFailed: "Cihazların yüklenemedi. Tekrar dene.",
  revokeFailed: "O cihazdan çıkış yapılamadı. Tekrar dene.",
  signOutHere: "Bu cihazdan çıkış yap",
  // Usage (local mode: the Gemini daily budget)
  geminiToday: (left: number, limit: number) => `Bugün kalan Gemini isteği: ${left.toLocaleString("tr-TR")} / ${limit.toLocaleString("tr-TR")}`,
  requestsToday: (left: number, limit: number) => `Bugün kalan istek: ${left.toLocaleString("tr-TR")} / ${limit.toLocaleString("tr-TR")}`,
  perModel: (model: string, count: number, limit: number) => `${model}: ${count.toLocaleString("tr-TR")} / ${limit.toLocaleString("tr-TR")} kullanıldı`,
  resets: (time: string) => `Pasifik gece yarısında (burada ${time}) sıfırlanır.`,
  localModels: "Bu kütüphane yerel model kullanıyor: günlük istek sınırı yok.",
  billed: (provider: string) => `Bu kütüphane ${provider} üzerinden çalışıyor: LORE günlük sınır koymaz.`,
  geminiNoneYet: "Bugün henüz Gemini isteği harcanmadı.",
  noneYet: "Bugün henüz istek harcanmadı.",
  usageUnavailable: "Kullanım bilgisi şu an alınamıyor.",
  // Appearance
  theme: "Tema",
  themeBasics: "Sistem, açık ve koyu",
  themeGroups: { dark: "Koyu temalar", light: "Açık temalar" } as Record<string, string>,
  motion: "Animasyonlar",
  motionOptions: { system: "Cihazı takip et", reduce: "Hareketi azalt" } as Record<string, string>,
  motionHint: "Hareketi azalt, animasyonları ve akış efektini kapatır.",
  // Reading
  world: "Açılış dünyası",
  worldHint: "Üst çubuktaki Dünya seçimiyle aynıdır.",
  allWorlds: "Tüm dünyalar",
  position: "Okuma ilerlemesi",
  positionHint: "Her kitabı bitti, okunuyor (kaldığın bölüm) veya başlanmadı olarak işaretle. LORE yalnızca okuduğun yere kadar olan metni kullanır.",
  positionOpen: "İlerlemeni aç",
  steps: "Nasıl bulunduğunu göster",
  stepsHint: "Her cevabın altında adımlar panelini varsayılan olarak açık tut.",
  booksHeading: "Kitaplar",
  autoProcess: "Yeni kitapları otomatik işle",
  autoProcessHint: "Kapalıyken eklenen kitap okumaya hazırdır; hakkında soru sormak istediğinde işlemeyi sen başlatırsın.",
  depth: "Varsayılan cevap derinliği",
  depthHint: "Soru kutusunun altındaki Derin analiz ayarıyla aynıdır.",
  depthOptions: { auto: "Otomatik", deep: "Derin açık", focused: "Derin kapalı" } as Record<string, string>,
  internals: "Teknik detayları göster",
  internalsHint: "Model adları, istek sayıları ve teknik hata mesajları.",
  // MCP connector
  mcpWhat: "LORE bu bilgisayarda bir MCP sunucusu çalıştırır. Bağlarsan Claude (veya herhangi bir MCP istemcisi) kütüphanende arama yapabilir, karakterlere bakabilir ve grafikte gezebilir; okuma ilerlemen uygulanır.",
  mcpWhatHosted: "MCP bağlantısı, Claude Desktop, Claude Code veya herhangi bir MCP istemcisinin kütüphanende arama yapmasını, karakterlere bakmasını ve grafikte gezmesini sağlar; okuma ilerlemen uygulanır.",
  mcpDesktop: "Claude Desktop",
  mcpDesktopHint: "Bunu claude_desktop_config.json dosyasına ekle (Settings, Developer, Edit Config), sonra Claude Desktop'ı yeniden başlat.",
  mcpCode: "Claude Code",
  mcpCodeHint: "Terminalde bir kez çalıştır. Claude Code gerektiğinde LORE'u kendisi başlatır.",
  mcpHttp: "HTTP",
  mcpHttpHint: "HTTP üzerinden bağlanan istemciler için. Sunucuyu başlat, sonra istemciyi adrese yönlendir. Yalnızca yerel (loopback).",
  mcpHttpClaude: "Sonra Claude Code için:",
  mcpHttpCommand: "HTTP başlatma komutu", mcpHttpAddress: "HTTP adresi", mcpCodeHttp: "Claude Code HTTP komutu",
  mcpCheck: "Kontrol et",
  mcpChecking: "Kontrol ediliyor…",
  mcpOk: "MCP sunucusu burada başlıyor.",
  mcpFailed: "MCP sunucusu burada başlayamıyor.",
  mcpCheckFailed: "Kontrol çalıştırılamadı. LORE hâlâ çalışıyor mu?",
  mcpNoLibrary: "Bu veri klasöründe henüz kütüphane bulunamadı.",
  mcpTools: (n: number) => `Sunduğu ${n} araç`,
  mcpLoading: "Bağlantı bilgileri yükleniyor…",
  // MCP connector, hosted accounts
  mcpAddress: "Sunucu adresi",
  mcpAddressLabel: "MCP sunucu adresi",
  mcpTokens: "Erişim anahtarları",
  mcpTokensHint: "Bir erişim anahtarı, tek bir MCP istemcisinin kütüphaneni okumasını sağlar: arama yapar, karakterlere bakar, kendi yapay zeka anahtarınla soru sorar. Hiçbir şeyi değiştiremez, hesap ayarlarını göremez. Her uygulama için ayrı bir tane oluştur, kullanmadıklarını iptal et.",
  mcpTokenName: "Anahtar adı",
  mcpTokenNamePlaceholder: "örn. Dizüstündeki Claude Code",
  mcpCreate: "Anahtar oluştur",
  mcpCreating: "Oluşturuluyor…",
  mcpTokenOnce: "Bu anahtarı şimdi kopyala. Bir daha gösterilmez.",
  mcpTokenLabel: "yeni anahtar",
  mcpTokenNone: "Henüz anahtar yok.",
  mcpTokenMax: (n: number) => `${n} anahtarın var, izin verilen en fazla sayı. Yenisi için birini iptal et.`,
  mcpTokenWhen: (created: string, used: string | null) => `Oluşturuldu: ${created}, ${used ? `son kullanım: ${used}` : "hiç kullanılmadı"}`,
  mcpTokenPrefix: (prefix: string) => `${prefix}…`,
  mcpTokenRevoke: "İptal et",
  mcpTokenRevokeLabel: (name: string) => `${name} anahtarını iptal et`,
  mcpTokenFailed: "Anahtar oluşturulamadı. Tekrar dene.",
  mcpTokenNameNeeded: "Önce anahtara bir ad ver.",
  mcpTokensFailed: "Anahtarların yüklenemedi. Tekrar dene.",
  mcpRevokeFailed: "O anahtar iptal edilemedi. Tekrar dene.",
  mcpSetup: "İstemci bağla",
  mcpSetupHint: "Her örnekte sunucu adresi doldurulmuş. Önce bir anahtar oluşturursan örneklere o da eklenir; yoksa <anahtarın> yazan yere kendi anahtarını koy.",
  mcpSetupCode: "Claude Code",
  mcpSetupCodeHint: "Terminalde bir kez çalıştır.",
  mcpSetupJson: "Herhangi bir MCP istemcisi (JSON ayarı)",
  mcpSetupJsonHint: "mcpServers dosyasıyla ayarlanan istemciler için, örneğin bir projenin .mcp.json dosyası.",
  mcpSetupCursor: "Cursor",
  mcpSetupCursorHint: "Bunu ~/.cursor/mcp.json dosyasına (veya projenin .cursor/mcp.json dosyasına) ekle.",
  mcpTokenPlaceholder: "<anahtarın>",
  mcpCheckHosted: "LORE'un MCP sunucusu hazır.",
  mcpClaudeAi: "claude.ai ve Claude Desktop",
  mcpClaudeAiSteps: [
    "claude.ai'da Settings, sonra Connectors'ı aç ve Add custom connector'ı seç.",
    "Adını LORE yap ve yukarıdaki sunucu adresini yapıştır. Gelişmiş ayarları boş bırak.",
    "Claude bir LORE sayfası açar: istenirse giriş yap, sonra Allow'u seç.",
    "Claude Desktop, claude.ai hesabındaki bağlantıları kullanır.",
  ],
  mcpClaudeAiOff: "claude.ai üzerinden bağlanmak için bu LORE sunucusunun https adresinde olması gerekir. Erişim anahtarları her yerde çalışır.",
  mcpConnections: "Bağlı uygulamalar",
  mcpConnectionsHint: "LORE izin sayfasından izin verdiğin uygulamalar. Bağlantıyı kesmek erişimi hemen sonlandırır.",
  mcpConnectionsNone: "Henüz bağlı uygulama yok.",
  mcpConnectionWhen: (created: string, used: string | null) => `Bağlandı: ${created}, ${used ? `son kullanım: ${used}` : "henüz kullanılmadı"}`,
  mcpDisconnect: "Bağlantıyı kes",
  mcpDisconnectLabel: (name: string) => `${name} bağlantısını kes`,
  mcpConnectionsFailed: "Bağlı uygulamaların yüklenemedi. Tekrar dene.",
  mcpDisconnectFailed: "O uygulamanın bağlantısı kesilemedi. Tekrar dene.",
  copy: "Kopyala", copied: "Kopyalandı",
  // Your data
  download: "Verilerimi indir",
  downloadHint: "Sohbetlerinin (her soru ve cevap) ve kitaplarının bilgilerinin (ad, yazar, seri, dünya) zip dosyası. Yapay zeka anahtarların asla dahil edilmez.",
  downloading: "Hazırlanıyor…",
  downloadFailed: "Verilerin indirilemedi. Tekrar dene.",
  libraryAt: "Kütüphanen burada",
  chatsAt: "Sohbetlerin burada tutuluyor",
  backup: "Yedeklemek için",
  backupHint: "Önce lore ui ve lore mcp işlemlerini durdur, sonra klasörü kopyala. Geri yüklemek için aynı yere geri koy.",
  // Admin
  adminLink: "Yönetim sayfasını aç",
  openTab: (tab: string) => `Ayarlar'da ${tab} sekmesini aç`,
  adminHint: "Bu sekmede açılır.",
};

// A friendly server error carries a reference the user can quote.
export const reference = (id?: string) => (id ? ` Başvuru no: ${id}` : "");

// Release step 6: the admin page's user controls and its log of admin actions.
export const ADMIN_USERS = {
  disable: "Devre dışı bırak", enable: "Etkinleştir", revoke: "Her yerden çıkış yaptır", remove: "Sil",
  confirmRemove: (email: string) => `${email} ve tüm verileri silinsin mi? Bu geri alınamaz.`,
  yes: "Evet, sil", cancel: "İptal",
  disabled: (email: string) => `${email} devre dışı bırakıldı ve çıkış yaptırıldı.`,
  enabled: (email: string) => `${email} yeniden giriş yapabilir.`,
  revoked: (email: string) => `${email} her yerden çıkış yaptırıldı.`,
  removed: (email: string) => `${email} silindi.`,
  events: "Yönetim kaydı", noEvents: "Henüz yönetim işlemi yok.",
  eventColumns: { when: "Ne zaman", admin: "Yönetici", action: "İşlem", target: "Kullanıcı" },
};

// The public pages' shared frame: the top bar and footer.
export const SITE = {
  brand: "LORE",
  brandLabel: "LORE ana sayfa",
  navLabel: "Ana menü",
  githubUrl: "https://github.com/Jatin-Roopchandani/LORE",
  githubLabel: (stars: string) => `GitHub'da LORE, ${stars} yıldızdan fazla`,
  // Shown when the real count isn't known (lore/web/stars.py).
  starsFallback: "300+",
  start: "Okumaya başla",
  startMore: " ücretsiz",
  openLore: "LORE'u aç",
  tagline: "LORE · açık kaynak bir okuyucu",
  footerLabel: "Altbilgi",
  guide: "Kılavuz",
  selfHosting: "Kendin barındır",
  github: "GitHub",
  privacy: "Gizlilik",
  terms: "Koşullar",
};

// The user guide and self-hosting pages (docs/*.md, rendered by web/src/pages/docs). Keep in step with
// lore/web/public_pages.py.
export const DOCS = {
  contents: "İçindekiler",
  image: (alt: string) => `${alt || "Görsel"} (GitHub'da)`,
  guide: { docTitle: "Kullanım kılavuzu · LORE", description: "LORE'u kendin çalıştır: komut satırı, web uygulaması, dünyalar, cevap türleri ve bir MCP istemcisi bağlama." },
  selfHosting: { docTitle: "Kendin barındırma · LORE", description: "LORE'u Docker ile kendi bilgisayarında veya sunucunda çalıştır: özel kütüphaneler, kendi yapay zeka modelin, yedekler ve ayarlar." },
};

// The homepage: a book whose spreads turn as you scroll, then the real app. Running text with inline marks is a list
// of Rich parts: a string is plain text; {name} a name that goes on the story map; {ev} a sentence the map can
// point at; {under} a phrase underlined by the reader's pen; {nowrap} parts that stay on one line.
export type PersonOrPlace = "watson" | "stamford" | "barts" | "criterion" | "holmes" | "afghanistan" | "baker";
export type Rich =
  | string
  | { em: string }
  | { b: string }
  | { i: string }
  | { br: true }
  | { cite: string }
  | { name: PersonOrPlace; text: string }
  | { ev: number; parts: Rich[] }
  | { under: string }
  | { nowrap: Rich[] };

const br: Rich = { br: true };

export const HOME = {
  title: "LORE · Ask your books",
  // The people and places of the sign-in pages' constellation (StoryGraph.tsx).
  heroGraph: {
    watson: "John Watson", stamford: "Stamford", criterion: "Criterion Bar", lab: "the hospital laboratory",
    afghanistan: "Afghanistan", maiwand: "Battle of Maiwand", murray: "Murray", baker: "221B Baker Street",
    lestrade: "Lestrade", yard: "Scotland Yard", holmes: "Sherlock Holmes",
    meetsAgain: "meets again", introduces: "introduces", sharesRooms: "shares rooms with",
  },

  book: {
    label: "LORE, as a book. Drag a page or use the arrow keys to turn.",
    spreads: ["Story", "Any line", "No spoilers", "Worlds & library", "Your AI & self-host"],
    pagesLabel: "Pages",
    previous: "Previous page",
    next: "Next page",
    skip: "Skip the book ↓",
    cue: "Scroll to see the features",
    turned: (spread: string) => `${spread}, page turned`,
  },

  // The story map's names: full and short.
  names: {
    watson: { full: "Dr. Watson", short: "Watson" },
    stamford: { full: "Stamford", short: "Stamford" },
    barts: { full: "Barts", short: "Barts" },
    criterion: { full: "Criterion Bar", short: "Criterion" },
    holmes: { full: "Sherlock Holmes", short: "Holmes" },
    afghanistan: { full: "Afghanistan", short: "Afghanistan" },
    baker: { full: "Baker Street", short: "Baker St" },
  },
  quotes: {
    dresser: "“a dresser under me”",
    atBarts: "“at Barts”",
    atBar: "“standing at the Criterion Bar”",
    introducing: "“introducing us”",
    beenIn: "“been in Afghanistan”",
    suite: "“a suite in Baker Street”",
  },
  nameToggle: (name: string) => `${name}: toggle on the map`,
  quoteLabel: (a: string, b: string, quote: string) => `${a} and ${b}: ${quote}. Show the sentence.`,

  story: {
    book: "A Study in Scarlet",
    chapter: "Chapter I",
    headline: "Read the book.",
    headlineAccent: "See the story.",
    lede: "An open-source ebook reader that maps who’s who, with the line that proves it.",
    paragraphs: [
      [{ ev: 0, parts: ["On the very day that ", { name: "watson", text: "I" }, " had come to this conclusion, I was standing at the ", { nowrap: [{ name: "criterion", text: "Criterion Bar" }, ","] }] }, " ",
        { ev: 1, parts: ["when some one tapped me on the shoulder, and turning round I recognized young ", { name: "stamford", text: "Stamford" }, ", who had been a dresser under me at ", { name: "barts", text: "Barts" }, "."] }],
      [{ ev: 2, parts: ["“Dr. Watson, Mr. ", { name: "holmes", text: "Sherlock Holmes" }, ",” said Stamford, introducing us."] }],
      [{ ev: 3, parts: ["“How are you?” he said cordially. … “You have been in ", { name: "afghanistan", text: "Afghanistan" }, ", ", { under: "I perceive" }, ".”"] }],
      [{ ev: 4, parts: ["“I have my eye on a suite in ", { name: "baker", text: "Baker Street" }, ",” he said\u00a0…"] }],
    ] as Rich[][],
    // The reader's pen, one list per line.
    notes: {
      hop: [["names hop"], ["across →"]] as Rich[][],
      meet: [["oh, they"], [{ em: "meet!" }]] as Rich[][],
      knows: [["he knows"], ["already."], [{ em: "HOW?" }]] as Rich[][],
    },
    scrollOr: "Scroll, or tap",
    tap: "Tap",
    aName: " a name.",
    mapPage: "Map the page",
    startOver: "Start over",
    stripLabel: "Story map so far",
  },

  map: {
    running: "The story, so far",
    chapter: "Ch. 1",
    label: "Story map",
    caption: "Any book becomes a graph you can explore: characters, places, events, timelines and a codex.",
    sample: "Maps and answers on these pages are sample content.",
    notes: {
      trouble: [["this one’s"], [{ em: "trouble." }]] as Rich[][],
      lost: [["one chapter"], ["in. already"], ["lost."]] as Rich[][],
    },
  },

  anyLine: {
    running: "Ask any line",
    tag: "Spoiler-safe",
    title: "Stuck on a line? Ask it.",
    body: "Select any sentence and ask what it means, who’s speaking, or why it matters. The answer comes from the book, and only from the pages you’ve read.",
    chips: ["What does it mean?", "Who’s speaking?", "Why does it matter?"],
    reader: "And it’s a proper reader: your place syncs with KOReader, and you don’t need an AI key to start.",
    cite: "ch. 1",
    // The first line is struck through.
    struck: "bed at 11",
    note: [["one more"], ["chapter."]] as Rich[][],
  },

  line: {
    book: "The Count of Monte Cristo",
    chapter: "Ch. 1",
    ask: "Ask about this line",
    note: [["wait, what"], ["does ", { em: "THIS" }], ["mean?"]] as Rich[][],
    // Paragraphs of chapter 1; {q} is a sentence that can be asked about (an index into `answers`).
    prose: [
      [{ q: 0, text: ["On the 24th of February, 1815, the look-out at Notre-Dame de la Garde signalled the three-master, the ", { i: "Pharaon" }, " from Smyrna, Trieste, and Naples."] as Rich[] }],
      ["As usual, a pilot put off immediately, and rounding the Château d’If, got on board the vessel between Cape Morgiou and Rion island."],
      ["Immediately, and according to custom, the ramparts of Fort Saint-Jean were covered with spectators; ",
        { q: 1, text: ["it is always an event at Marseilles for a ship to come into port, especially when this ship, like the ", { i: "Pharaon" }, ", has been built, rigged, and laden at the old Phocée docks, and belongs to an owner of the city."] as Rich[] }],
      [{ q: 2, text: ["The ship drew on and had safely passed the strait, which some volcanic shock has made between the Calasareigne and Jaros islands; had doubled Pomègue, and approached the harbor under topsails, jib, and spanker, but so slowly and sedately that the idlers, with that instinct which is the forerunner of evil, asked one another what misfortune could have happened on board."] as Rich[] },
        " However, those experienced in navigation saw plainly that if any accident had occurred, it was not to the vessel herself, for she bore down with all the evidence of being skilfully handled, the anchor a-cockbill, the jib-boom guys already eased off, and standing by the side of the pilot, who was steering the ", { i: "Pharaon" }, " towards the narrow entrance of the inner port, was a young man, who, with activity and vigilant eye, watched every motion of the ship, and repeated each direction of the pilot."],
      ["The vague disquietude which prevailed among the spectators had so much affected one of the crowd that he did not await the arrival of the vessel in harbor, but jumping into a small skiff, desired to be pulled alongside the ", { i: "Pharaon" }, ", which he reached as she rounded into La Réserve basin."],
    ] as (Rich | { q: number; text: Rich[] })[][],
    answers: [
      { q: "What is the Pharaon?", a: "A three-masted ship coming in from Smyrna, Trieste and Naples. The look-out has just signalled it, on 24 February 1815.", src: "“…signalled the three-master, the Pharaon…”" },
      { q: "Why the crowd?", a: "Any arrival draws spectators in Marseilles, and this one more so: the Pharaon was built and laden in the city’s old docks and belongs to a local owner.", src: "“…belongs to an owner of the city.”" },
      { q: "Why does this matter?", a: "The ship is coming in far too slowly, and the people watching take that as bad news. Up to this line, nobody on shore knows what has happened.", src: "“…so slowly and sedately that the idlers… asked one another what misfortune could have happened on board.”" },
    ],
  },

  sealed: {
    running: "A Study in Scarlet",
    tag: "Spoiler-safe",
    title: "Unread pages stay sealed.",
    body: "Set your place, or just read. LORE answers from the chapters behind your bookmark and never looks past it.",
    artLabel: "A book: chapters one and two lie open, chapters three to fourteen are pressed shut under a wax seal",
    open: "chapters 1–2",
    shut: "chapters 3–14",
    note: [["not read"], ["yet ="], ["not"], [{ em: "answered." }]] as Rich[][],
  },

  stop: {
    running: "Ask",
    tag: "You’re on ch. 2",
    title: "Answers that stop where you are.",
    body: "Ask anything about the story so far. Every answer cites the text.",
    question: "Who is Sherlock Holmes?",
    answer: ["By his own account, a consulting detective. ", { cite: "ch. 2" }, " Watson, who now shares rooms with him at 221B Baker Street, has been listing the odd gaps and depths in what he knows. ", { cite: "ch. 2" }] as Rich[],
    source: "“I’m a consulting detective, if you can understand what that is.”",
    sealedTitle: "Chapters 3–14: sealed.",
    sealedBody: "LORE hasn’t read them for you yet.",
    note: [["no spoilers."], ["he doesn’t"], ["even ", { em: "hint." }]] as Rich[][],
  },

  worlds: {
    running: "Worlds and series",
    tag: "Sherlock Holmes",
    title: "Many books, one world.",
    body: "Books in a series share one graph, and LORE keeps your place in each.",
    artLabel: "Holmes and Watson link both books; characters of the second book join them; the third book is sealed",
    both: ["Watson", "Holmes"],
    first: ["Stamford", "Lestrade", "Gregson"],
    second: ["Mary Morstan", "Mrs. Forrester"],
    sealed: "book three · sealed until you read it",
    legend: "Red came from book one, blue from book two, amber from both.",
    note: [["same"], ["Holmes."], ["new"], ["trouble."]] as Rich[][],
  },

  library: {
    running: "Library",
    tag: "Your shelves",
    title: "Start with a classic.",
    body: "Add free books from Project Gutenberg in one click, or open the sample book.",
    coverLabel: (title: string, author: string) => `${title} by ${author}`,
    covers: {
      scarlet: { title: ["A Study", "in Scarlet"], author: "Arthur Conan Doyle" },
      monte: { title: ["The Count of", "Monte Cristo"], author: "Alexandre Dumas" },
      pride: { title: ["Pride and", "Prejudice"], author: "Jane Austen" },
      frank: { title: ["Franken-", "stein"], author: "Mary Shelley" },
      moby: { title: ["Moby-Dick"], author: "Herman Melville" },
      drac: { title: ["Dracula"], author: "Bram Stoker" },
    },
    sticky: ["lend", br, "Dracula to", br, "nobody.", br, "ever."] as Rich[],
    stickyPhone: [["lend Dracula to nobody. ever."]] as Rich[][],
  },

  yourAi: {
    running: "Your AI",
    tag: "Or none",
    title: "Bring the model you trust.",
    body: "Reading needs no model. Maps and answers run on the one you choose.",
    rows: [
      { name: "Gemini", how: "the free tier works", badge: "free to start" },
      { name: "Claude or OpenAI", how: "with your own key", badge: "your key" },
      { name: "Ollama, llama.cpp", how: "also vLLM and LM Studio", badge: "local" },
    ],
    mcp: "Claude can search your library too, through LORE’s MCP server, still within your reading position.",
    note: [["my old"], ["GPU has"], ["a hobby"], ["now."]] as Rich[][],
  },

  selfHost: {
    running: "Open source",
    tag: "MIT",
    title: "Run the whole thing yourself.",
    body: "One Docker Compose file. Private libraries for you and the people you add.",
    comment: "# with Docker",
    commands: [
      "curl -fsSLO https://raw.githubusercontent.com/Jatin-Roopchandani/LORE/main/docker-compose.yml",
      "docker compose up -d",
      'docker compose logs lore | grep "setup code"',
    ],
    open: "# open http://localhost:8080",
    local: "With a local model, every word stays at home.",
    code: "Code on GitHub →",
    note: [["the end."], ["(of the"], ["tour. go"], ["read!)"]] as Rich[][],
  },

  real: {
    title: "Here’s the real app.",
    line: {
      title: "Ask about any line.",
      body: ["Select a sentence while you read, then choose ", { b: "Ask about this" }, " or ", { b: "What is this?" }, " Your question starts from the words in front of you, and the answer cites the passages it came from."] as Rich[],
      alt: "The LORE reader on chapter 1 of A Study in Scarlet, with a sentence selected and two buttons beside it: Ask about this, and What is this?",
      note: ["point at it, ", br, "ask it."] as Rich[],
    },
    graph: {
      title: "See who’s who, with the line that proves it.",
      body: ["Map a book and its people, places and groups become a graph. Open anyone for a profile written only from what you’ve read, each fact linked to the passage it came from."] as Rich[],
      alt: "The LORE graph for The Eye of the World, read up to chapter 3, with a character’s profile open: a short introduction and a chapter reference beside each fact",
      note: ["receipts! ", br, "every fact ", br, "has one."] as Rich[],
    },
    limit: {
      title: "No spoilers past your page.",
      body: ["Say where you are in each book. Answers, the graph and character profiles stop there, and books you haven’t started stay out of it."] as Rich[],
      alt: "The reading progress panel: A Study in Scarlet set to Reading, chapter 2; The Sign of the Four not started. It says LORE only uses what you’ve read.",
      note: ["chapter 3? ", br, "never ", br, "heard of it."] as Rich[],
    },
  },

  after: {
    title: "Turn to chapter one.",
    body: "Sign-up is open to everyone, and reading needs no AI key. Or self-host it: LORE is open source.",
    selfHost: "Or self-host on GitHub",
  },

  // The faint names in the night sky.
  sky: ["Dr. Watson", "Stamford", "Sherlock Holmes", "Criterion Bar", "Afghanistan", "Baker Street", "Barts", "Mercédès", "Dantès", "Marseilles"],
};

// The blog and FAQ (web/content): pre-rendered written pages in the homepage's style.
export const BLOG = {
  title: "Blog",
  docTitle: "Blog · LORE",
  lede: "Notes on reading with LORE: asking about books without spoilers, using your library from Claude, and how it works.",
  byline: "By Jatin Roopchandani",
  back: "← All posts",
  faqLink: "Questions about LORE? Read the FAQ",
  notFound: "Post not found",
  footerBlog: "Blog",
  footerFaq: "FAQ",
};

// Privacy and terms (release step 7): short, plain and accurate to how LORE works. A section is a heading and its
// paragraphs; a paragraph given as a list of strings is a bulleted list.
export interface LegalSection { h: string; body: (string | string[])[] }
export const LEGAL = {
  updatedLabel: "Last updated",
  updated: "5 November 2026",
  // TODO(user): confirm this address exists and is read.
  contact: "privacy@jrvn.site",
  privacy: {
    title: "Privacy",
    docTitle: "Privacy · LORE",
    lede: "What LORE keeps about you, where it goes, and how to delete it, in plain English.",
    sections: [
      { h: "What we store", body: [[
        "Your account: your email address and your name.",
        "How you sign in: the Google or GitHub account, or the email address, linked to your account.",
        "Your books, in your own library, and everything LORE makes from them: the text, the graph of people, places and events, and the search index. Nothing is shared between readers.",
        "Your chats: the questions you ask and LORE’s answers.",
        "A trace of each question, for 30 days: your question, the book passages LORE read and the AI model’s replies, so that an answer you report can be looked into. Only LORE’s administrators can read traces.",
        "Reports you send with “Report this answer”, and your note.",
        "Usage counts: how many AI requests you make each day.",
        "Your AI key, encrypted. After you add it, LORE only ever shows its last four characters.",
        "Waitlist requests: your email and, if you tell us, what you’re reading.",
      ]] },
      { h: "Where it goes", body: [
        "Your books and questions go to your own AI provider, under your own key: Gemini (Google), Claude (Anthropic) or OpenAI, whichever you connect. To build a book’s graph, LORE sends the book’s text; when you ask, it sends your question and the passages it found. Your provider’s terms cover what it receives: on Gemini’s free tier, for example, Google may use it to improve its products.",
        "The search index (the embeddings) is made on our own server, not by an outside service.",
        "Sign-in and invite emails are sent through Resend, an email delivery service, which receives your email address to deliver them. If you sign in with Google or GitHub, they tell us your email address and name.",
        "Our server keeps logs of requests, including your IP address, to keep LORE running and safe.",
        "Nothing is sold or shared. There are no ads and no third-party analytics.",
      ] },
      { h: "Cookies", body: [
        "Two cookies, both needed to sign you in: a session cookie that keeps you signed in, and a CSRF cookie that stops other sites from making requests as you. While you sign in with Google or GitHub, one more cookie holds that sign-in for up to 10 minutes. There are no tracking cookies.",
        "Your browser also keeps a few display choices, such as your theme, on your own device.",
      ] },
      { h: "Keeping and deleting", body: [
        "Traces are deleted after 30 days.",
        "You can remove your AI key at any time from the account menu.",
        "Deleting a chat hides it at once and deletes its traces. Its text is removed for good when your history needs the room, or when you delete your account.",
        "“Delete my account”, in the account menu, removes everything: your library and books, chats, traces, reports, usage counts, your key and your sign-ins. A waitlist request under your email is anonymised.",
      ] },
      { h: "Contact", body: ["Questions about your data, or a request to see or delete it: write to privacy@jrvn.site."] },
    ] as LegalSection[],
  },
  terms: {
    title: "Terms",
    docTitle: "Terms · LORE",
    lede: "The few rules of LORE’s beta, in plain English.",
    sections: [
      { h: "The beta", body: [
        "LORE is in a private, invite-only beta. It is provided as is: it may have bugs or get things wrong, and it may change or stop at any time.",
        "Answers are written by an AI model from your books. LORE cites the passages behind every sentence, so check anything that matters against them.",
        "If these terms change, the date at the top changes too.",
      ] },
      { h: "Your books", body: [
        "Upload only books you own, for your own personal use. Your books stay yours: LORE uses them only to answer your questions.",
      ] },
      { h: "Your AI key", body: [
        "You are responsible for your AI key and its usage, including any limits or charges from your provider. LORE uses it only for your own books and questions.",
      ] },
      { h: "Fair use", body: [
        "Use LORE as a reader would. No abuse and no scraping: no automated or bulk requests, no attempts to reach other readers’ data, and nothing that overloads or attacks the service.",
      ] },
      { h: "Accounts", body: [
        "We can disable an account that misuses the service. You can delete yours at any time with “Delete my account”.",
      ] },
      // TODO(user): who provides LORE (name or company), the governing law and where disputes are heard.
      { h: "The legal details", body: [
        "Who provides LORE, and the law that governs these terms, will be set out here before invitations go out. Questions meanwhile: privacy@jrvn.site.",
      ] },
    ] as LegalSection[],
  },
};

// Settings → AI providers in local mode: a self-hosted model on an OpenAI-compatible server (lore/web/local_model.py).
export const LOCAL_MODEL = {
  reasoningLabel: "Akıl yürütme",
  reasoningChoices: { auto: "Otomatik (OpenRouter'da kapalı)", off: "Kapalı", low: "Düşük", default: "Modelin varsayılanı" } as Record<string, string>,
  reasoningHint: "Düşünen bir model tüm cevabını akıl yürütmeye harcayıp kesilebilir. Kapalı (veya Düşük) bunu önler.",
  nowUsing: "Şu an kullanılan",
  source: { saved: "burada seçildi", "lore.toml": "lore.toml'dan" } as Record<string, string>,
  activeLine: (name: string, model: string | null, where: string | null) =>
    [name, model, where ? `adres: ${where}` : null].filter(Boolean).join(" · "),
  lead: "Kendi bilgisayarında veya ağında çalışan, llama-server, vLLM, LM Studio ya da Ollama (/v1 adresi) ile sunulan bir model. Hiçbir şey makinenden dışarı çıkmaz.",
  addressLabel: "Sunucu adresi",
  modelLabel: "Model adı",
  modelHint: "Sunucunun bildiği şekliyle, örn. Ollama'da qwen2.5:3b-instruct-q4_K_M.",
  noAnswer: "Bu adreste henüz yanıt veren bir sunucu yok. Başlat ya da adresi kontrol et.",
  keyLabel: "API anahtarı (isteğe bağlı)",
  keyKept: "Bir anahtar kayıtlı. Korumak için bunu boş bırak.",
  keyPlaceholder: "Yalnızca sunucun istiyorsa",
  clearKey: "Kayıtlı anahtarı unut",
  use: "Bu modeli dene ve kullan",
  testing: "Deneniyor… (ilk istek modeli yükleyebilir)",
  testFailed: "Bağlanılamadı.",
  tryAgain: "Tekrar dene",
  stillOff: "Hâlâ yanıt vermiyor.",
  saved: "Kaydedildi. Kitap işleme ve sorular artık bu modeli kullanıyor.",
  remove: "Kullanmayı bırak (lore.toml'a dön)",
  removed: "lore.toml'a dönüldü.",
  sizeNote: "Küçük modeller (yaklaşık 14B altı) belirgin şekilde daha zayıf grafik ve cevap üretir; büyük olan daha iyidir.",
  errors: {
    bad_request: "Adresi (http:// veya https:// ile başlar) ve model adını kontrol et.",
    unreachable: "LORE'a şu an ulaşılamıyor. Tekrar dene.",
  } as Record<string, string>,
  saveFailed: "Kaydedilemedi. Tekrar dene.",
};
// Self-host mode (LORE_SELFHOST): first-run setup, password sign-in, people and the AI provider for everyone.
export const SELFHOST = {
  setupTitle: "Yönetici hesabını oluştur",
  setupLead: "Bu yeni bir LORE sunucusu. Şimdi oluşturduğun hesap onu yönetir: kişiler ekleyebilir ve herkesin kullanacağı yapay zeka modelini seçebilirsin.",
  codeLabel: "Kurulum kodu",
  codeHint: "LORE başladığında sunucu günlüğüne tek kullanımlık bir kod yazdı. Docker ile: docker compose logs lore | grep \"setup code\"",
  codeMissing: "Sunucu günlüğündeki kurulum kodunu gir.",
  wrongCode: "Bu kurulum kodu doğru değil. Sunucu günlüğünden kopyala: docker compose logs lore | grep \"setup code\"",
  nameLabel: "Adın (isteğe bağlı)",
  emailLabel: "E-posta adresi",
  passwordLabel: "Parola",
  confirmLabel: "Parolayı onayla",
  newPasswordLabel: "Yeni parola",
  currentPasswordLabel: "Mevcut parola",
  passwordHint: "En az 8 karakter.",
  createAdmin: "Yönetici hesabı oluştur",
  creating: "Oluşturuluyor…",
  mismatch: "İki parola eşleşmiyor.",
  tooShort: "En az 8 karakter kullan.",
  emailMissing: "E-posta adresini gir.",
  setupDone: "Yönetici hesabı zaten var.",
  goSignIn: "Giriş yap",
  failed: "İşlem olmadı. Sunucunun çalıştığını kontrol edip tekrar dene.",
  signInTitle: "Giriş yap",
  signInLead: "LORE kütüphanene giriş yap.",
  signInButton: "Giriş yap",
  signingIn: "Giriş yapılıyor…",
  invalid: "E-posta ve parola eşleşmiyor.",
  rateLimited: "Çok fazla deneme. Birkaç dakika bekle ve tekrar dene.",
  forgot: "Parolanı mı unuttun? Bu sunucuyu yöneten kişiden sıfırlamasını iste.",
  setTitle: "Parolanı seç",
  setLead: (email: string) => `${email} için. Bu LORE sunucusuna girişte bunu kullanacaksın.`,
  setButton: "Parolayı kaydet ve giriş yap",
  saving: "Kaydediliyor…",
  linkInvalid: "Bu bağlantının süresi dolmuş veya kullanılmış. Bu sunucuyu yöneten kişiden yeni bir bağlantı iste.",
  // Settings → Account
  passwordSection: "Parola",
  changePassword: "Parolayı değiştir",
  changed: "Parola değiştirildi. Diğer cihazlarından çıkış yapıldı.",
  wrongCurrent: "Mevcut parolan doğru değil.",
  // The admin page
  people: "Kişiler",
  peopleLead: "Her kişinin kendi özel kütüphanesi ve okuma ilerlemesi olur.",
  addPerson: "Kişi ekle",
  personEmail: "E-posta",
  personName: "Ad (isteğe bağlı)",
  personPassword: "Parola (isteğe bağlı)",
  personPasswordHint: "Boş bırakırsan kendi parolasını seçmesi için açacağı bir bağlantı alır.",
  add: "Ekle",
  added: (email: string) => `${email} artık giriş yapabilir.`,
  addedWithLink: (email: string) => `${email} adresine bu bağlantıyı gönder (bir kez çalışır, 7 gün geçerli):`,
  exists: "Bu e-postayla zaten bir hesap var.",
  resetPassword: "Parolayı sıfırla",
  resetLink: "Sıfırlama bağlantısı al",
  resetDone: (email: string) => `${email} parolası değiştirildi ve cihazlarından çıkış yapıldı.`,
  resetLinkFor: (email: string) => `${email} adresine yeni parola seçmesi için bu bağlantıyı gönder (bir kez çalışır, 7 gün geçerli):`,
  newPasswordFor: (email: string) => `${email} için yeni parola`,
  set: "Ayarla",
  cancel: "İptal",
  noPassword: "henüz parola yok",
  // The admin page → AI provider for everyone
  providerTitle: "Herkes için yapay zeka sağlayıcısı",
  providerLead: "Kendi anahtarını eklememiş herkes için soruları cevaplayan ve kitapları işleyen model.",
  providerNone: "Henüz ayarlanmadı: sen birini seçene kadar her kişi kendi anahtarını kullanmalı.",
  providerNow: (label: string, model: string | null) => `Şu an: ${label}${model ? ` (${model})` : ""}`,
  choices: { gemini: "Gemini", anthropic: "Claude", openai: "OpenAI", openai_compatible: "Yerel model" } as Record<string, string>,
  providerLabel: "Sağlayıcı",
  keyLabel: "API anahtarı",
  keyKept: (last4: string) => `Kayıtlı anahtar ${last4} ile bitiyor. Korumak için boş bırak.`,
  keyFromEnv: "Sunucuda LORE_LLM_API_KEY değerindeki anahtar kullanılıyor. Burada kaydedilen anahtar onun yerine geçer.",
  modelHintCloud: "Gemini için isteğe bağlı; Claude veya OpenAI için model kimliği (boş bırakırsan LORE'un önerisi kullanılır).",
  addressHint: "OpenAI uyumlu bir sunucu, örn. llama.cpp'nin llama-server'ı. Docker içinden bu bilgisayardaki sunucunun adresi http://host.docker.internal:<portu>/v1 olur (llama-server 0.0.0.0 üzerinde dinlemelidir).",
  localModelHint: "Sunucunun bildiği model adı (llama-server'da herhangi bir ad çalışır).",
  test: "Bağlantıyı test et",
  testing: "Deneniyor…",
  testOk: (model: string, seconds: number) => `Çalışıyor: ${model} ${seconds} sn'de yanıt verdi.`,
  testFailed: "Test başarısız oldu.",
  save: "Herkes için kaydet",
  remove: "Kaldır",
  saved: "Kaydedildi. Kendi anahtarı olmayan herkes artık bunu kullanıyor.",
  removed: "Kaldırıldı. Her kişinin artık kendi anahtarı gerekli.",
  usingServer: (label: string) => `Yöneticinin ayarladığı sunucu ${label} kullanılıyor. Aşağıdan yine kendi anahtarını ekleyebilirsin.`,
  onboardAdmin: "Bu sunucuyu sen yönetiyorsun: herkes için yapay zeka modelini yönetim sayfasından seç.",
  onboardAdminLink: "Yönetim sayfasını aç",
  onboardUser: "Ya da bu sunucuyu yöneten kişiden herkes için bir model ayarlamasını iste.",
};

// Reading progress sync from KOReader (Settings → Reading, the Library and the progress list).
// Settings → Reading progress sync: the step-by-step guide for someone who has never set up KOReader sync. Open until
// sync is set up, then folded away. Menu names are KOReader's own.
export const KOSYNC_GUIDE = {
  toggle: "Nasıl kurarım? (adım adım)",
  stepsLabel: "KOReader okuma ilerlemesi eşitlemesini kurmak",
  koreader: "KOReader",
  koreaderUrl: "https://koreader.rocks",
  newTab: "(yeni sekmede açılır)",
  install: "uygulamasını e-okuyucuna veya telefonuna kur (ücretsiz; Android'de F-Droid'de ve GitHub sürümler sayfasında bulunur).",
  installPre: "",
  sameFile: "Aynı kitap dosyasını iki yere de koy: LORE'a yükle ve aynı dosyayı cihazına kopyala. Kitabı başka bir yerden"
    + " tekrar indirme; KOReader kitabı dosyasından tanır, başka bir kopya eşleşmez.",
  register: "KOReader'da kitabı aç, ekranın üstüne dokun, sonra Tools (İngiliz anahtarı) \u2192 Progress sync \u2192"
    + " Register / Login yolunu izle. Bir kullanıcı adı ve parola belirle. Custom sync server ayarlamazsan KOReader'ın"
    + " ücretsiz sunucusu (sync.koreader.rocks) kullanılır.",
  push: "Aynı Progress sync menüsünde Automatically keep documents in sync seçeneğini işaretle ya da biraz oku ve Push"
    + " progress from this device now seçeneğine bas.",
  connect: "Burada: aynı sunucuyu, kullanıcı adını ve parolayı gir; Standard ve File contents seçili kalsın; sonra Bağlantıyı dene,"
    + " Kaydet ve Şimdi eşitle.",
  check: "Kitabın altında Bağlandı yazar ve okuma ilerlemen KOReader'da bulunduğun bölümü izler.",
  notFound: "\u201cSunucuda bulunamadı\u201d mı yazıyor? KOReader'dan ilerlemeyi bir kez daha gönder ve aynı dosya olduğunu kontrol et.",
  full: "Tam rehber",
  fullUrl: "https://github.com/Jatin-Roopchandani/LORE/blob/main/docs/guide.md#syncing-reading-progress-from-koreader",
  fullRest: " başka sunucuları (Booklore, Komga, Kavita, Calibre-Web Automated) ve konumların bölümlerle nasıl eşleştiğini anlatır (İngilizce).",
};

export const KOSYNC = {
  title: "Okuma ilerlemesi eşitleme",
  lead: "KOReader'da mı okuyorsun? Buradan bağla; LORE her kitapta nerede olduğunu kendisi takip eder, böylece cevaplar"
    + " önünde olanı spoiler etmez. LORE ilerlemeni yalnızca okur, asla değiştirmez.",
  servers: "KOReader'ın ücretsiz sunucusunun yanında kendi koreader-sync-server, Booklore, Komga, Kavita"
    + " ve Calibre-Web Automated ile de çalışır.",
  advanced: "Diğer eşitleme sunucuları ve seçenekler",
  addressLabel: "Eşitleme sunucusu",
  addressPlaceholder: "https://sync.koreader.rocks",
  // KOReader's own free sync server, the one its Progress sync uses unless told otherwise.
  defaultServer: "https://sync.koreader.rocks",
  useDefault: "KOReader'ın ücretsiz sunucusunu kullan",
  addressHint: "KOReader'da giriş yaptığın sunucu (Tools \u2192 Progress sync). Orada hiçbir şeyi değiştirmeden kayıt olduysan"
    + " KOReader'ın ücretsiz sunucusunu kullan.",
  addressOther: "Başka sunucu: KOReader'a verdiğin adresi yolu ile birlikte kullan, örn. \u2026/api/koreader (Booklore),"
    + " \u2026/koreader (Komga) veya \u2026/kosync (Calibre-Web Automated).",
  addressHosted: "lore.jrvn.site üzerinde adres https:// ile başlamalı ve herkese açık internette olmalı.",
  userLabel: "Kullanıcı adı",
  userHint: "Komga: Komga API anahtarını kullanıcı adına yaz.",
  passwordLabel: "Parola",
  passwordKept: "Bir parola kayıtlı. Korumak için bunu boş bırak.",
  modeLabel: "Sunucu türü",
  modes: { standard: "Standart KOSync", cwa: "Calibre-Web Automated (Basic auth)" } as Record<"standard" | "cwa", string>,
  modeHint: "Standart sunucular parolanın yalnızca özetini (hash) alır ve LORE de yalnızca onu saklar. Calibre-Web Automated parolanın kendisiyle giriş yapar; bu yüzden LORE onu şifreli saklar.",
  hashLabel: "Kitapları şuna göre eşle",
  hashes: { binary: "Dosya içeriği (KOReader varsayılanı)", filename: "Dosya adı" } as Record<"binary" | "filename", string>,
  sameFile: "Bir kitap yalnızca e-okuyucundaki dosya, LORE'a yüklediğin dosyayla birebir aynıysa bağlanır. Dönüştürülmüş,"
    + " yeniden indirilmiş veya bir kütüphane uygulamasında (örn. Calibre'nin üst veri eklemesi) düzenlenmiş kopya eşleşmez.",
  test: "Bağlantıyı dene",
  testing: "Deneniyor…",
  testOk: "Bağlandı: eşitleme sunucusu girişini kabul etti.",
  testFailed: "Bağlanılamadı.",
  save: "Kaydet",
  saving: "Kaydediliyor…",
  saved: "Kaydedildi. LORE her sorudan önce ve 10 dakikada bir eşitler.",
  remove: "Eşitlemeyi kapat",
  removed: "Eşitleme kapalı. Okuma ilerlemen olduğu yerde kalır.",
  saveFailed: "Kaydedilemedi. Tekrar dene.",
  syncNow: "Şimdi eşitle",
  syncing: "Eşitleniyor…",
  never: "Henüz eşitlenmedi.",
  lastSynced: (when: string) => `Son eşitleme: ${when}.`,
  lastError: (message: string) => `Son eşitleme olmadı: ${message}`,
  moved: (titles: string[]) => (titles.length ? `İlerlemen şu kitaplarda güncellendi: ${titles.join(", ")}.` : "Sunucuda yeni bir şey yok."),
  booksTitle: "Kitapların",
  statuses: {
    linked: "Bağlandı",
    not_found: "Sunucuda bulunamadı",
    unhashable: "Bağlanamaz (özgün dosya yok)",
    unchecked: "Henüz kontrol edilmedi",
    error: "Kontrol edilemedi",
  } as Record<"linked" | "not_found" | "unhashable" | "unchecked" | "error", string>,
  statusHints: {
    not_found: "E-okuyucunda aç ya da yüklediğin dosyayla aynı olduğunu kontrol et.",
    unhashable: "LORE yüklediğin dosyayı artık saklamıyor; bu yüzden KOReader kimliğini hesaplayamaz.",
  } as Partial<Record<"linked" | "not_found" | "unhashable" | "unchecked" | "error", string>>,
  percent: (fraction: number) => `%${Math.round(fraction * 100)}`,
  // The progress list and the Library: one short line per book.
  synced: (percent: string | null, device: string | null) =>
    `KOReader'dan eşitlendi${percent ? ` · ${percent}` : ""}${device ? ` · ${device}` : ""}`,
  libraryTag: { linked: "KOReader: bağlı", not_found: "KOReader: bulunamadı", unhashable: "KOReader: bağlanamaz" } as
    Partial<Record<"linked" | "not_found" | "unhashable" | "unchecked" | "error", string>>,
  privacy: "LORE sunucu adresini, kullanıcı adını, parolayı (veya yalnızca özetini) ve her kitap için KOReader kimliğini ve okunan son konumu saklar.",
};

// The app shell (Explore | Read, the chat panel) and Read mode.
// The scope chip: which books and how much of them the app is using (see scope.ts).
// Explore with nothing started: why the graph is empty, and the way out.
export const UNSTARTED = {
  one: "Bu kitaba henüz başlamadın; gösterilecek bir şey yok.",
  many: "Bu kitapların hiçbirine henüz başlamadın; gösterilecek bir şey yok.",
  start: "Okumaya başla",
};

export const SCOPE = {
  open: "Dünya, kitaplar ve spoiler sınırı", dialog: "Dünya, kitaplar ve spoiler sınırı", worldHeading: "Dünya", booksHeading: "Gösterilen kitaplar",
  books: (n: number) => (n === 1 ? "1 kitap" : `${n} kitap`),
  booksOf: (shown: number, total: number) => (shown === total ? (total === 1 ? "1 kitap" : `${total} kitap`) : `${total} kitaptan ${shown} tanesi`),
  noBooks: "Kitap yok", noneSetUp: "Henüz bir şey ayarlanmadı", noBooksShown: "Gösterilen kitap yok",
  limitOff: "Spoiler sınırı kapalı", limitOffShort: "Sınır yok",
  worldsLimited: (k: number) => `${k} dünyada sınır açık`, limitsOn: "sınırlar açık",
  filter: "Kitapları filtrele", filterNone: (q: string) => `“${q}” ile eşleşen kitap yok.`,
  selectAll: "Tümünü seç", clear: "Temizle",
  notStarted: "Başlanmadı: cevaplarda henüz kullanılmıyor",
  notGraphed: "henüz grafiğe eklenmedi", entities: (n: number | string) => `${n} varlık`,
  onlyGraphed: "Yalnızca grafiği hazır kitaplar aranabilir. Kalanlar hâlâ işleniyor.",
};

export const SHELL = {
  menu: "Daha fazla", modeLabel: "Görünüm", explore: "Keşfet", read: "Oku",
  exploreHint: "Bilgi ağı ve kronoloji", readHint: "Kitaplarını oku",
  chat: "Sohbet", chatShow: "Sohbeti göster", chatHide: "Sohbeti gizle", chatShortcut: "Ctrl+\\",
  chatToggleHint: (open: boolean) => `Sohbeti ${open ? "gizle" : "göster"} (Ctrl+\\)`,
  chatClose: "Sohbeti kapat",
  library: "Kütüphane", addBook: "Kitap ekle", navLabel: "Ana menü", navOpen: "Menü", navClose: "Menüyü kapat",
};

export const READER = {
  region: "Okuyucu", contents: "İçindekiler", contentsHide: "İçindekileri gizle", bookLabel: "Kitap",
  textSettings: "Aa", textSettingsLabel: "Metin ayarları", fontSize: "Yazı boyutu", family: "Yazı tipi",
  serif: "Serif", sans: "Sans", readingMode: "Okuma", spread: "İki sayfa yan yana (geniş ekranlar)", turnAnim: "Sayfa çevirme animasyonu", frontMatterEyebrow: "Ön kısım", scroll: "Kaydır", pages: "Sayfalar",
  frontMatter: "Ön kısım", backMatter: "Arka kısım", chapterEyebrow: (n: number) => `${n}. Bölüm`,
  statusPage: (page: number, pages: number) => `Sayfa ${page} / ${pages}`,
  statusPageHint: "Bu yazı boyutu için tahmini",
  syncPrompt: (page: number, device: string | null) => `${page}. sayfadan devam et${device ? ` (${device} cihazından eşitlendi)` : " (eşitlendi)"}?`,
  syncContinue: "Devam et",
  prevPage: "Önceki sayfa", nextPage: "Sonraki sayfa", openChat: "Kitap hakkında sor", openChatShort: "Sor", pagesHint: "Sayfaları ok tuşları, Boşluk, kenarlara tıklama veya kaydırma ile çevir.", lineWidth: "Satır genişliği", narrow: "Dar", medium: "Orta", wide: "Geniş",
  prev: "\u2039 Önceki", next: "Sonraki \u203a", prevLabel: "Önceki bölüm", nextLabel: "Sonraki bölüm",
  chapterTitle: (n: number | null, heading: string | null) => (n ? `${n}. Bölüm${heading ? ` \u00b7 ${heading}` : ""}` : heading ?? "Ön veya arka kısım"),
  chapterItem: (n: number, heading: string | null) => (heading ? `${n} \u00b7 ${heading}` : `${n}. Bölüm`),
  failed: "Bu bölüm açılamadı.", retry: "Tekrar dene",
  noBooks: "Burada okumak için bir kitap ekle.", noBooksPicked: "Okumak için bir kitap seç.",
  sceneBreak: "Sahne arası",
  askAbout: "Bunun hakkında sor", whatIsThis: "Bu nedir?", selectionLabel: "Seçilen pasaj",
  whatIsQuestion: (quote: string) => `“${quote}” burada neye işaret ediyor?`,
  attached: (chapter: number | undefined) => (chapter ? `${chapter}. bölümden pasaj` : "Kitaptan pasaj"),
  attachedLabel: "Eklenen pasaj", detach: "Eklenen pasajı kaldır",
  askAttachedPlaceholder: "Bu pasaj hakkında sor\u2026",
  openCitation: "Oku bölümünde aç \u203a", openCitationLabel: "Bu pasajı kitapta aç",
  positionPrompt: (n: number) => `${n}. bölümü okuyorsun — spoiler sınırını buraya taşıyalım mı?`,
  positionMove: "Buraya taşı", positionKeep: "Şimdi değil", positionMoved: "Spoiler sınırı taşındı.",
};

// Setting a book up: the one offer to process it (ProcessOffer, wherever a feature needs a processed book), the dialog
// that does it (provider, estimate, start), and the note when it is ready.
export const OFFER = {
  read: "Bu kitap hakkında soru sor ve kimin kim olduğunu gör; asla kaldığın sayfanın ötesine geçmeden.",
  explore: "Kimin kim olduğunu ve nasıl bağlandıklarını gör; asla kaldığın sayfanın ötesine geçmeden.",
  exploreTitle: "Grafiğini görmek için bir kitap ayarla",
  chat: (title: string) => `“${title}” hakkında cevap vermek için LORE kitabı bir yapay zeka modeliyle bir kez okur.`,
  select: "Bu pasaj hakkında cevap vermek için LORE kitabı bir yapay zeka modeliyle bir kez okur.",
  // A book that is already set up (the sample): only asking needs the reader's own key.
  askNeedsKey: "Bu kitap zaten ayarlandı. Hakkında soru sormak kendi yapay zeka anahtarını kullanır.",
  askAnyNeedsKey: "Soru sormak kendi anahtarınla bir yapay zeka modeli kullanır.",
  setUp: "Ayarla",
  addKey: "Anahtarını ekle",
  process: "İşle",
  notNow: "Şimdi değil",
  never: "Bu kitap için önerme",
  label: "Bu kitabı ayarla",
  exampleGraph: "LORE'un çizdiği grafikten bir örnek: karakterler ve mekânlar, aralarındaki bağla birleşmiş",
  exampleNames: ["Alice", "Rabbit", "Queen", "Garden", "Hatter"],
  // The dialog.
  title: "Bu kitabı ayarla",
  providerTitle: "Bir yapay zeka modeli bağla",
  unreachable: (server: string | undefined, address: string) =>
    `${server === "ollama" ? "Ollama çalışmıyor" : "Model sunucusu yanıt vermiyor"}: ${address}. Başlat ya da başka bir sağlayıcı seç.`,
  checking: "Kontrol ediliyor\u2026",
  free: (requests: number, time: string, perDay: number) =>
    `Yaklaşık ${requests.toLocaleString("tr-TR")} istek: Gemini'nin ücretsiz katmanında kabaca ${time} (günde ${perDay.toLocaleString("tr-TR")}). `
    + "Büyük kitaplar yarına kalabilir; LORE kendisi devam eder.",
  local: (time: string) => `Kendi modelinde kabaca ${time}.`,
  paid: (requests: number, time: string, usd: number | null) =>
    `Yaklaşık ${requests.toLocaleString("tr-TR")} istek, kabaca ${time}`
    + `${usd != null ? `, yaklaşık $${usd.toFixed(2)}` : ""}; kendi hesabına faturalanır. Bu bir tahmindir.`,
  estimateFailed: "Bu kitap tahmin edilemedi. Yine de başlatabilirsin.",
  future: "Bundan sonra eklediğim kitapları da işle",
  start: "Başlat",
  starting: "Başlatılıyor\u2026",
  cancel: "İptal",
  // While it runs, under the page: the progress in full, or folded to a chip.
  chip: (stage: string, percent: number | null) => `Hazırlanıyor: ${stage}${percent != null ? ` %${percent}` : ""}`,
  chipQueued: "Hazırlanıyor: başlamayı bekliyor",
  chipPaused: "Hazırlama duraklatıldı; kendisi ya da Kütüphane'den devam eder.",
  progressTitle: "Hazırlanıyor",
  progressLabel: (title: string) => `${title} hazırlanıyor`,
  fold: "Küçült",
  keepReading: "Okumaya devam edebilirsin. Grafik ve sohbet hazır olunca LORE sana haber verir.",
  ready: (title: string) => `Hazır: ${title} hakkında sor`,
  readyAsk: "Sor",
  readyDismiss: "Kapat",
};
