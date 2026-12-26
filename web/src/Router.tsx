import { lazy, Suspense } from "react";
import { Admin } from "./pages/Admin";
import { Consent } from "./pages/Consent";
import { ContinueSignIn } from "./pages/ContinueSignIn";
import { PageShell } from "./pages/PageShell";
import { PasswordSignIn } from "./pages/PasswordSignIn";
import { SetPassword } from "./pages/SetPassword";
import { Setup } from "./pages/Setup";
import { SignIn } from "./pages/SignIn";
import { Waitlist } from "./pages/Waitlist";
import { Loading } from "./components/Loading";
import { AUTH, LOADING } from "./messages";
import { isMulti, isSelfhost, pageFor } from "./routing";

// The reading app (and its graph library) is loaded only for /app, so the sign-in and public pages stay small.
const App = lazy(() => import("./App"));
// The public pages have chunks of their own, with their CSS and fonts.
const Home = lazy(() => import("./pages/home/Home"));
const Legal = lazy(() => import("./pages/site/Legal"));
// The user and self-hosting guides: docs/*.md, in their own chunk.
const Docs = lazy(() => import("./pages/docs/Docs"));
// The blog, its posts and the FAQ: their own chunk, with the Markdown they render.
const Blog = lazy(() => import("./pages/blog/Blog"));

export default function Router({ pathname = window.location.pathname, multi = isMulti(), selfhost = isSelfhost() }:
  { pathname?: string; multi?: boolean; selfhost?: boolean }) {
  switch (pageFor(pathname, multi)) {
    case "app": return <Suspense fallback={<Loading screen label={LOADING.app} />}><App /></Suspense>;
    case "home": return <Suspense fallback={null}><Home /></Suspense>;
    // Self-host mode: email and password, the first-run admin, and the admin's set-password links.
    case "signin": return selfhost ? <PasswordSignIn /> : <SignIn />;
    case "setup": return <Setup />;
    case "setpassword": return <SetPassword />;
    case "verify": return <ContinueSignIn />;
    case "consent": return <Consent />;
    case "waitlist": return <Waitlist />;
    case "admin": return <Admin />;
    case "privacy": return <Suspense fallback={null}><Legal kind="privacy" /></Suspense>;
    case "terms": return <Suspense fallback={null}><Legal kind="terms" /></Suspense>;
    case "guide": return <Suspense fallback={null}><Docs slug="guide" /></Suspense>;
    case "selfhosting": return <Suspense fallback={null}><Docs slug="self-hosting" /></Suspense>;
    case "blog": return <Suspense fallback={null}><Blog page={{ kind: "index" }} /></Suspense>;
    case "faq": return <Suspense fallback={null}><Blog page={{ kind: "faq" }} /></Suspense>;
    case "post": return <Suspense fallback={null}><Blog page={{ kind: "post", slug: pathname.replace(/\/+$/, "").slice("/blog/".length) }} /></Suspense>;
    default: return <PageShell><p>{AUTH.notFound}</p><a href="/">{AUTH.back}</a></PageShell>;
  }
}
