// FORK: VERBATIM from TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
// (SHA recorded in 07-06-SUMMARY.md). DO NOT EDIT — Pitfall E mitigation:
// every edit increases the upstream-merge conflict surface for forks.
import { useEffect } from "react";
import { useLocation } from "react-router";

export function ScrollToTop() {
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo({
      top: 0,
      left: 0,
      behavior: "smooth",
    });
  }, [pathname]);

  return null;
}
