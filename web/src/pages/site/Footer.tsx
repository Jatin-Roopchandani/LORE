import { BLOG, SITE } from "../../messages";

// The footer of every public page. The homepage has no FAQ link; the written pages keep theirs.
export function Footer({ faq = false }: { faq?: boolean }) {
  return (
    <footer className="lp-foot">
      <span>{SITE.tagline}</span>
      <nav aria-label={SITE.footerLabel}>
        <a href="/guide">{SITE.guide}</a>
        <a href="/self-hosting">{SITE.selfHosting}</a>
        <a href="/blog">{BLOG.footerBlog}</a>
        {faq && <a href="/faq">{BLOG.footerFaq}</a>}
        <a href={SITE.githubUrl}>{SITE.github}</a>
        <a href="/privacy">{SITE.privacy}</a>
        <a href="/terms">{SITE.terms}</a>
      </nav>
    </footer>
  );
}
