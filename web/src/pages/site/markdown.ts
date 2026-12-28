import { Marked } from "marked";

// Markdown to HTML for the written pages: the same when pre-rendered and in the browser. `extend` adds a page's own
// rules (the guides' links and headings) without touching the shared parser.
export function toHtml(markdown: string, ...extend: Parameters<Marked["use"]>): string {
  return new Marked({ gfm: true }, ...extend).parse(markdown, { async: false }) as string;
}
