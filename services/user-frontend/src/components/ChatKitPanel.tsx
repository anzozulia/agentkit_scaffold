import { useState } from "react";
import { ChatKit, useChatKit } from "@openai/chatkit-react";
import {
  AGENTKIT_CHATKIT_API_URL,
  AGENTKIT_CHATKIT_DOMAIN_KEY,
} from "../lib/config";
import { IMAGE_ATTACHMENT_ACCEPT, MAX_UPLOAD_BYTES } from "../lib/uploads";
import type { ColorScheme } from "../hooks/useColorScheme";
import ChatKitErrorFallback from "./ChatKitErrorFallback";

type Props = {
  scheme: ColorScheme;
  /** Called when ChatKit relays a 401 from any /api/chatkit* request. */
  onSessionExpired: () => void;
};

const STARTSCREEN_GREETING =
  "Hi! How can I help with your order, catalog, or returns today?";

/**
 * ChatKitPanel — UFE-03 ChatKit panel mount + UFE-04 401-relay + UFE-07 theme polish.
 *
 * Forked from `customer-support/frontend/src/components/ChatKitPanel.tsx` per
 * 07-RESEARCH §1 lines 366-379 + 07-PATTERNS lines 271-313. Five edits to upstream:
 * 1. Drop `customer_profile/update` widget effect (no customer-context panel in v1).
 * 2. Drop `widgets.onAction` (we have no custom widgets).
 * 3. Set `startScreen.prompts: []` (D-13 — pure messaging, no starter prompts).
 * 4. Add `application/pdf` to `composer.attachments.accept` (Phase 4 D-08 allowlist).
 * 5. `threadItemActions.feedback: false` (out of scope for v1; v2 / FUT-02).
 *
 * Self-hosted (Phase 4 D-19 LOCKED): `useChatKit({ api: { url, domainKey,
 * uploadStrategy: { type: "two_phase" } } })`. No `client_secret` / `getClientSecret`.
 * The HttpOnly cookie minted by POST /api/chatkit/session is the wire credential.
 *
 * onError: 401 → onSessionExpired() → App resets useChatSession → pre-chat re-prompt
 * (UFE-04 sliding-TTL behaviour). Non-401 errors fall through to console.error
 * (POL-04 polish lives in Phase 8).
 */
export default function ChatKitPanel({ scheme, onSessionExpired }: Props) {
  const [errorState, setErrorState] = useState<boolean>(false);

  const chatkit = useChatKit({
    api: {
      url: AGENTKIT_CHATKIT_API_URL,
      domainKey: AGENTKIT_CHATKIT_DOMAIN_KEY,
      uploadStrategy: { type: "two_phase" },
    },
    theme: {
      colorScheme: scheme,
      color: {
        grayscale: { hue: 220, tint: 6, shade: scheme === "dark" ? -1 : -4 },
        accent: {
          primary: scheme === "dark" ? "#f8fafc" : "#0f172a",
          level: 1,
        },
      },
      radius: "round",
    },
    startScreen: {
      greeting: STARTSCREEN_GREETING,
      prompts: [], // D-13: pure messaging, no starter prompts
    },
    composer: {
      placeholder: "Ask a question…",
      attachments: {
        enabled: true,
        maxSize: MAX_UPLOAD_BYTES, // 25 MB (Phase 4 D-08)
        accept: IMAGE_ATTACHMENT_ACCEPT, // PNG/JPEG/WEBP/PDF
      },
      dictation: { enabled: false }, // out of scope; v2 (FUT-04 voice)
    },
    threadItemActions: { feedback: false },
    onError: ({ error }) => {
      // RESEARCH §1 lines 460-471: ChatKit surfaces HTTP errors via onError.
      // Status shape isn't documented uniformly across versions; cover both
      // common locations.
      const status =
        (error as { status?: number; response?: { status?: number } } | undefined)
          ?.status ??
        (error as { response?: { status?: number } } | undefined)?.response
          ?.status;
      if (status === 401) {
        // 401 → re-prompt (UFE-04). Do NOT show the "Something went wrong."
        // banner — the user is bounced back to the pre-chat screen instead.
        onSessionExpired();
        return;
      }
      // Non-401: surface the inline UI-SPEC fallback (UFE-07 / POL-04 hook).
      setErrorState(true);
      console.error("[chatkit] error", error);
    },
  });

  return (
    <div className="relative flex h-full w-full flex-col">
      <ChatKit
        control={chatkit.control}
        className="block min-h-0 flex-1"
      />
      {errorState && (
        <ChatKitErrorFallback onRetry={() => setErrorState(false)} />
      )}
    </div>
  );
}
