import { render, screen } from "@testing-library/react";
import { pageFor } from "../../routing";
import { GUIDES, renderDoc, rewriteLink, slugify } from "./content";
import Docs from "./Docs";

test("links written for GitHub point at this site's page, or at the file on GitHub", () => {
  const repo = "https://github.com/Jatin-Roopchandani/LORE/blob/main";
  expect(rewriteLink("#quick-start")).toBe("#quick-start");
  expect(rewriteLink("https://docker.com")).toBe("https://docker.com");
  expect(rewriteLink("guide.md#worlds")).toBe("/guide#worlds");
  expect(rewriteLink("self-hosting.md")).toBe("/self-hosting");
  expect(rewriteLink("../README.md#run-it-yourself")).toBe(`${repo}/README.md#run-it-yourself`);
  expect(rewriteLink("../.env.example")).toBe(`${repo}/.env.example`);
  expect(rewriteLink("how-it-works.md")).toBe(`${repo}/docs/how-it-works.md`);
});

test("headings get GitHub's anchors, repeats numbered; images become links; tables can scroll", () => {
  expect(slugify("Free classics (Project Gutenberg)")).toBe("free-classics-project-gutenberg");
  expect(slugify("A model on your own machine (llama.cpp)")).toBe("a-model-on-your-own-machine-llamacpp");
  const doc = renderDoc("# T\n\n## `lore ask`\n\n## Same\n\n## Same\n\n![A graph](images/a.png)\n\n|a|\n|-|\n|b|\n");
  expect(doc.title).toBe("T");
  expect(doc.html).toContain('<h2 id="lore-ask">');
  expect(doc.html).toContain('id="same-1"');
  expect(doc.html).toContain('href="https://github.com/Jatin-Roopchandani/LORE/raw/main/docs/images/a.png"');
  expect(doc.html).not.toContain("<img");
  expect(doc.html).toContain('<div class="h-table"><table>');
  expect(doc.html).not.toContain("<h1");
});

test("every #link in the real guides finds its heading, in either file", () => {
  const ids = (html: string) => new Set([...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]));
  const pages = { "/guide": ids(GUIDES.guide.html), "/self-hosting": ids(GUIDES["self-hosting"].html) };
  for (const [path, doc] of [["/guide", GUIDES.guide], ["/self-hosting", GUIDES["self-hosting"]]] as const) {
    for (const [, to, id] of doc.html.matchAll(/href="(\/guide|\/self-hosting)?#([^"]+)"/g)) {
      expect(pages[(to ?? path) as keyof typeof pages], `${path} -> ${to ?? ""}#${id}`).toContain(id);
    }
    expect(doc.html).not.toMatch(/href="(?!https?:|mailto:|#|\/)/);
  }
});

test("a long guide without its own contents list gets one", () => {
  expect(GUIDES.guide.contents.length).toBeGreaterThan(6);
  expect(GUIDES["self-hosting"].contents).toEqual([]);
  render(<Docs slug="guide" signedIn={false} />);
  expect(screen.getByRole("heading", { level: 1, name: GUIDES.guide.title })).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "İçindekiler" })).toBeInTheDocument();
  expect(document.title).toBe(GUIDES.guide.docTitle);
});

test("the guides have their own addresses", () => {
  expect(pageFor("/guide", true)).toBe("guide");
  expect(pageFor("/self-hosting/", true)).toBe("selfhosting");
  expect(pageFor("/guide", false)).toBe("app");
});
