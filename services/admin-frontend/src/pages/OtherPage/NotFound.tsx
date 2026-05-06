// FORK: edited (Phase 7 plan 07-07a) — adapted from TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
// Edits vs upstream:
//   - dropped <PageMeta> import (component lifted in a later plan; Phase 7 v1
//     does not need an in-route document title widget — handled by index.html)
//   - dropped <GridShape> import + usage (decorative SVG component lifted in
//     a later plan; route remains text-only for v1)
//   - dropped /images/error/{404,404-dark}.svg references (asset not lifted
//     in v1; route renders without the illustration — copy still communicates
//     "not found")
// Rationale: Pitfall E mitigates against unnecessary upstream divergence, but
// blocking compile-time errors for assets/components not in this plan's
// scope take precedence (deviation Rule 3). Future plans lifting PageMeta /
// GridShape / 404 SVGs may restore the upstream shape verbatim.
import { Link } from "react-router";

export default function NotFound() {
  return (
    <div className="relative flex flex-col items-center justify-center min-h-screen p-6 overflow-hidden z-1">
      <div className="mx-auto w-full max-w-[242px] text-center sm:max-w-[472px]">
        <h1 className="mb-8 font-bold text-gray-800 dark:text-gray-200 text-title-md dark:text-white/90 xl:text-title-2xl">
          ERROR
        </h1>

        <p className="mt-10 mb-6 text-base text-gray-700 dark:text-gray-300 dark:text-gray-400 sm:text-lg">
          We can&rsquo;t seem to find the page you are looking for!
        </p>

        <Link
          to="/"
          className="inline-flex items-center justify-center rounded-lg border border-gray-300 bg-white px-5 py-3.5 text-sm font-medium text-gray-700 dark:text-gray-300 shadow-theme-xs hover:bg-gray-50 hover:text-gray-800 dark:text-gray-200 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-400 dark:hover:bg-white/[0.03] dark:hover:text-gray-200"
        >
          Back to Home Page
        </Link>
      </div>
      <p className="absolute text-sm text-center text-gray-500 -translate-x-1/2 bottom-6 left-1/2 dark:text-gray-400">
        &copy; {new Date().getFullYear()} - TailAdmin
      </p>
    </div>
  );
}
