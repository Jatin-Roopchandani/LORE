// Where the "Ask about this line" button and the reader's note sit beside the chosen sentence.
export function placeAsk(root: ParentNode, phone: boolean): void {
  const button = root.querySelector<HTMLElement>(".hp-askpop");
  const line = root.querySelector<HTMLElement>('[data-hp="ask"][aria-pressed="true"]');
  const note = root.querySelector<HTMLElement>('[data-hp="ask-note"]');
  const page = button?.closest<HTMLElement>(".hp-pg");
  if (!button || !line || !note || !page) return;
  if (phone) { button.style.left = button.style.top = note.style.top = ""; return; }
  // Offsets ignore the leaf's transform, so this is right even while the page is turning.
  const margin = parseFloat(getComputedStyle(page).paddingRight), top = Math.max(4, line.offsetTop);
  button.style.left = `${page.clientWidth - margin + 10}px`;
  button.style.top = `${top}px`;
  note.style.top = `${top + button.offsetHeight + 10}px`;
}
