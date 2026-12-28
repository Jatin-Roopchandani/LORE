import "@fontsource-variable/newsreader/opsz.css";
import { SITE } from "../../messages";
import { GithubMark } from "../authIcons";
import { Logo } from "../Logo";
import { useStars } from "./session";
import { StartButton } from "./StartButton";

// The top bar of every public page: the mark and wordmark, the repository with its stars, and one button.
export function TopBar({ signedIn }: { signedIn: boolean }) {
  const stars = useStars();
  return (
    <nav className="lp-bar" aria-label={SITE.navLabel}>
      <a className="lp-lock" href="/" aria-label={SITE.brandLabel}>
        <svg viewBox="0 0 260 64" aria-hidden="true">
          <Logo size={64} />
          <text x="76" y="47" fontFamily="'Newsreader Variable', Newsreader, Georgia, serif" fontWeight="600" fontSize="44"
            letterSpacing="2.6" fill="#E3E9EF">{SITE.brand}</text>
        </svg>
      </a>
      <a className="lp-gh" href={SITE.githubUrl} aria-label={SITE.githubLabel(stars.replace(/\+$/, ""))}>
        <GithubMark size={32} />
        <svg className="lp-star" viewBox="0 0 24 24" aria-hidden="true">
          <path fill="currentColor" d="M12 2.2l3 6.3 6.9.9-5 4.8 1.2 6.8L12 17.7 5.9 21l1.2-6.8-5-4.8 6.9-.9z" />
        </svg>
        <b>{stars}</b>
      </a>
      <StartButton signedIn={signedIn} className="lp-btn is-primary" compact />
    </nav>
  );
}
