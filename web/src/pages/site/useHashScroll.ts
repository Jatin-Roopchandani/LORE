import { useEffect } from "react";

// A signed-in visitor's page is drawn after the browser looked for the address's #anchor: go there now.
export function useHashScroll() {
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id && window.scrollY === 0) document.getElementById(id)?.scrollIntoView?.({ behavior: "instant" });
  }, []);
}
