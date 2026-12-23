/// <reference types="vite/client" />
import { Renderer, Tokens } from "marked";
import guide from "../../../../docs/guide.md?raw";
import selfHosting from "../../../../docs/self-hosting.md?raw";
import { DOCS, SITE } from "../../messages";
import { toHtml } from "../site/markdown";

// The guides on the site are docs/*.md themselves, bundled at build time: never a second copy of the text. Links
// written for GitHub are pointed at this site's page where there is one, otherwise at the file on GitHub.
export interface Heading { id: string; text: string; level: number }
export interface Doc { title: string; html: string; contents: Heading[] }

const PAGES: Record<string, string> = { "guide.md": "/guide", "self-hosting.md": "/self-hosting" };

// `href` as written in a file under docs/.
export function rewriteLink(href: string): string {
  if (/^([a-z][a-z0-9+.-]*:|#|\/\/)/i.test(href)) return href;
  const url = new URL(href, "https://repo.invalid/docs/");
  const page = url.pathname.startsWith("/docs/") ? PAGES[url.pathname.slice("/docs/".length)] : undefined;
  return page ? page + url.hash : `${SITE.githubUrl}/blob/main${url.pathname}${url.hash}`;
}

// The anchor GitHub gives a heading, so the documents' own #links work here too.
export const slugify = (text: string) => text.trim().toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, "").replace(/\s/g, "-");

const unescape = (html: string) => html.replace(/<[^>]+>/g, "").replace(/&quot;/g, '"').replace(/&#39;/g, "'")
  .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

export function renderDoc(source: string): Doc {
  const title = /^# (.+)$/m.exec(source)?.[1] ?? "";
  const body = source.replace(/^# .+$/m, "");
  const headings: Heading[] = [];
  const seen = new Map<string, number>();
  const base = Renderer.prototype;
  const html = toHtml(body, {
    walkTokens(token) {
      if (token.type === "link") token.href = rewriteLink(token.href);
    },
    renderer: {
      heading({ tokens, depth }: Tokens.Heading) {
        const inner = this.parser.parseInline(tokens), text = unescape(inner), slug = slugify(text);
        const repeat = seen.get(slug) ?? 0;
        seen.set(slug, repeat + 1);
        const id = repeat ? `${slug}-${repeat}` : slug;
        headings.push({ id, text, level: depth });
        return `<h${depth} id="${id}">${inner}</h${depth}>\n`;
      },
      // The site serves no images from the repository: a link to the picture instead.
      image({ href, text }: Tokens.Image) {
        const url = rewriteLink(href).replace("/blob/main/", "/raw/main/");
        return `<a href="${url}">${DOCS.image(text)}</a>`;
      },
      table(token: Tokens.Table) {
        return `<div class="h-table">${base.table.call(this, token)}</div>`;
      },
    },
  });
  // A long document gets a contents list, unless it opens with its own.
  const ownList = /\]\(#/.test(body.split(/^## /m)[0]);
  const contents = headings.filter((h) => h.level === 2 || h.level === 3);
  return { title, html, contents: !ownList && contents.length > 6 ? contents : [] };
}

export const GUIDES = {
  guide: { ...DOCS.guide, ...renderDoc(guide) },
  "self-hosting": { ...DOCS.selfHosting, ...renderDoc(selfHosting) },
};
export type GuideSlug = keyof typeof GUIDES;
