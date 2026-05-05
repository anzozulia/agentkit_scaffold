// FORK: edited (Phase 7 plan 07-07a) — based on TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
// Edits vs upstream:
//   - dropped <PageMeta> import + usage (component lifted in a later plan;
//     v1 admin uses index.html for the document title)
//   - dropped <AuthLayout> wrapper (component lifted in a later plan; v1
//     uses a minimal centered card per UI-SPEC §"Login" — D-33)
//   - dropped sign-up link / "Don't have an account?" copy entirely
//     (single seeded admin per Phase 3 D-01; UI-SPEC §"Voice constraints"
//     forbids marketing copy)
// Body: imports <SignInForm> from "../../components/auth/SignInForm"
// (created by 07-07b). This file is the route component; the form
// component owns the actual POST /api/admin/auth/login flow.
import SignInForm from "../../components/auth/SignInForm";

export default function SignIn() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50 px-4 py-12 dark:bg-gray-900">
      <div className="w-full max-w-md">
        <SignInForm />
      </div>
    </div>
  );
}
