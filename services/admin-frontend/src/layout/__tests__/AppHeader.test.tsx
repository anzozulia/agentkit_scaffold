// FILE PURPOSE: Wave-0 stub for items 3 (no UUID chip; admin email is the
// JWT email claim, not sub) + 4 (Logout button moves to AppSidebar). Populated
// by plan 07.2-07 ("Admin chrome — items 1, 2, 3, 4, 5").
import { describe, it } from "vitest";

describe("AppHeader — item 3 (UUID chip removal)", () => {
  it.skip(
    "renders admin email from JWT 'email' claim, not 'sub' UUID (Wave 0 stub - populated in plan 07.2-07)",
    () => {
      // After plan 07.2-07: render <AppHeader /> with a localStorage JWT whose
      // `sub` is a UUID and `email` is "admin@example.com". Assert the visible
      // text is "admin@example.com" (the email), NOT the UUID.
      // Selector: data-testid="admin-email" (preserved from existing render).
    },
  );

  it.skip(
    "does NOT render any UUID-shaped string in the header (Wave 0 stub - populated in plan 07.2-07)",
    () => {
      // Regex: /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/.
      // No DOM text node should match.
    },
  );
});

describe("AppHeader — item 4 (Logout removal from header)", () => {
  it.skip(
    "does NOT render a Logout button in the header (Wave 0 stub - populated in plan 07.2-07)",
    () => {
      // queryByRole('button', { name: /log out/i }) inside <AppHeader />
      // returns null (the button moved to AppSidebar per item 4).
    },
  );
});
