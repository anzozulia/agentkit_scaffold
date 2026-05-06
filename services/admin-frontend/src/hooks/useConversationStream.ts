// services/admin-frontend/src/hooks/useConversationStream.ts
//
// THE Pitfall #15 mitigation. Subscribes to the admin WS endpoint
// (Phase 6 D-46 subprotocol auth `Bearer.<jwt>`) and folds incoming
// frames into the TanStack Query cache via `setQueryData`.
//
// Invariants (RESEARCH §3 "Invariants" lines 805-812 — encoded by tests):
//   1. ONLY writer to ['conversation', id] cache: queryClient.setQueryData
//      via merger. NEVER useState. NEVER a parallel store.
//   2. WebSocket instance lives in useRef (not state). Strict-Mode safe
//      via the useEffect cleanup that closes the prior connection before
//      the next mount runs.
//   3. Snapshot frame REPLACES cache (D-35: snapshot-on-every-connect).
//   4. Live event frames DEEP-MERGE by id matching (turn.id +
//      tool_call.id). Pure mergeFrame function — fully unit-testable.
//   5. Reconnect is silent (D-11) — hook returns void; no UI badge.
//      Backoff schedule: 1s, 2s, 4s, 8s, 16s, cap 30s; unbounded attempts.
//
// Pitfall mitigations:
//   - Pitfall B: backend echoes the EXACT subprotocol string
//     (`Bearer.<jwt>` — note the dot, NOT `Bearer <jwt>` with space).
//     Phase 6 D-46 verified.
//   - Pitfall C: TanStack Query staleTime: 0 for ['conversation', id]
//     prevents refetch races with this handler.
//   - Pitfall D: cleanup closes WS + clears reconnect timer; the
//     `cancelled` flag short-circuits any in-flight reconnect.
//
// In-flight tool_call_started type note: ToolCallDetail.completed_at is
// typed `string` (non-nullable) and duration_ms is `number` (non-nullable)
// because the backend snapshot/REST shape only emits fully-completed tool
// calls. For optimistic in-flight live events we synthesise the missing
// fields (empty string + 0) so the cache row is well-formed when the
// matching tool_call_completed event arrives. The render-side ToolCallCard
// only reads these on completed cards (turn_completed has fired); pre-
// completion the card is rendered with the started-state placeholders.
// See plan 07-12 §<action> note for the alternative type-change route
// (rejected here to preserve the locked types/api.ts shape for v1).

import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type {
  ConversationDetailResponse,
  ToolCallDetail,
  TurnDetail,
  WsFrame,
} from "../types/api";

export function useConversationStream(
  conversationId: string,
  enabled: boolean,
): void {
  const queryClient = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);

  useEffect(() => {
    console.log("[ws] hook effect fired", { conversationId, enabled });
    if (!enabled) {
      console.log("[ws] hook disabled, returning early");
      return;
    }

    let cancelled = false;

    const connect = () => {
      if (cancelled) {
        console.log("[ws] connect aborted (cancelled)");
        return;
      }
      const jwt = localStorage.getItem("jwt");
      if (!jwt) {
        console.warn("[ws] connect aborted (no jwt in localStorage)");
        return;
      }

      // Phase 6 D-46 subprotocol auth — `Bearer.<jwt>`.
      // Phase 7.1-06 sets VITE_BACKEND_URL="" (same-origin via Vite proxy) so we must
      // fall back to window.location.origin — `new WebSocket("/api/...")` is invalid
      // (WebSocket requires absolute ws:// or wss:// URL); the browser silently fails
      // to connect, AI turns publish to an empty subscriber set, and live updates
      // never reach the FE. Surfaced during 07.2 manual UAT 2026-05-06.
      const backendOrigin = import.meta.env.VITE_BACKEND_URL || window.location.origin;
      const url = `${backendOrigin.replace(/^http/, "ws")}/api/admin/ws/conversations/${conversationId}`;
      console.log("[ws] connecting", { url, jwtLen: jwt.length });
      let ws: WebSocket;
      try {
        ws = new WebSocket(url, [`Bearer.${jwt}`]);
      } catch (err) {
        console.error("[ws] WebSocket constructor threw", err);
        return;
      }
      wsRef.current = ws;

      ws.onopen = () => {
        console.log("[ws] OPEN", { url, subprotocol: ws.protocol });
        reconnectAttemptRef.current = 0;
      };

      ws.onmessage = (ev: MessageEvent) => {
        let frame: WsFrame;
        try {
          frame = JSON.parse(ev.data) as WsFrame;
        } catch {
          console.error("[ws] malformed frame", ev.data);
          return;
        }
        console.log("[ws] frame", frame.type, frame);
        if (frame.type === "ping") return;
        if (frame.type === "snapshot") {
          // SNAPSHOT REPLACES cache (D-35).
          queryClient.setQueryData<ConversationDetailResponse>(
            ["conversation", conversationId],
            frame.data,
          );
          return;
        }
        // Live event — deep-merge into existing cache. If the snapshot
        // hasn't arrived yet we drop the event; the next snapshot will
        // re-sync everything.
        queryClient.setQueryData<ConversationDetailResponse | undefined>(
          ["conversation", conversationId],
          (old) => {
            if (!old) return old;
            return mergeFrame(old, frame);
          },
        );
      };

      ws.onclose = (e) => {
        console.log("[ws] CLOSE", { code: e.code, reason: e.reason, wasClean: e.wasClean });
        if (cancelled) return;
        wsRef.current = null;
        scheduleReconnect();
      };

      ws.onerror = (e) => {
        console.error("[ws] ERROR", e);
      };
    };

    const scheduleReconnect = () => {
      if (cancelled) return;
      const attempt = reconnectAttemptRef.current;
      // 1s, 2s, 4s, 8s, 16s, cap 30s (D-11).
      const delayMs = Math.min(30_000, 1_000 * 2 ** attempt);
      console.log(
        `[ws] reconnect attempt ${attempt + 1} in ${delayMs}ms`,
      );
      reconnectTimerRef.current = window.setTimeout(() => {
        reconnectAttemptRef.current += 1;
        connect();
      }, delayMs);
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
    };
  }, [conversationId, enabled, queryClient]);
}

/**
 * Pure deep-merge function — fully unit-testable. Snapshot/ping handled
 * in the hook; this function only sees live event frames (turn_started,
 * turn_completed, tool_call_started, tool_call_completed, handoff).
 */
export function mergeFrame(
  cached: ConversationDetailResponse,
  frame: Exclude<WsFrame, { type: "snapshot" | "ping" }>,
): ConversationDetailResponse {
  switch (frame.type) {
    case "turn_started": {
      const exists = cached.turns.some((t) => t.id === frame.data.turn_id);
      if (exists) return cached;
      const newTurn: TurnDetail = {
        id: frame.data.turn_id,
        agent_name: frame.data.agent_name,
        role: frame.data.role,
        content: "", // filled by turn_completed
        started_at: frame.data.started_at,
        completed_at: null,
        duration_ms: null,
        input_tokens: null,
        output_tokens: null,
        total_tokens: null,
        reasoning_tokens: null,
        model: frame.data.model,
        error: null,
        tool_calls: [],
      };
      return { ...cached, turns: [...cached.turns, newTurn] };
    }
    case "turn_completed": {
      return {
        ...cached,
        turns: cached.turns.map((t) =>
          t.id === frame.data.turn_id
            ? {
                ...t,
                completed_at: frame.data.completed_at,
                duration_ms: frame.data.duration_ms,
                input_tokens: frame.data.input_tokens,
                output_tokens: frame.data.output_tokens,
                total_tokens: frame.data.total_tokens,
                reasoning_tokens: frame.data.reasoning_tokens,
                content: frame.data.content,
                error: frame.data.error,
              }
            : t,
        ),
      };
    }
    case "tool_call_started": {
      return {
        ...cached,
        turns: cached.turns.map((t) =>
          t.id === frame.data.turn_id
            ? {
                ...t,
                tool_calls: [
                  ...t.tool_calls,
                  // Optimistic in-flight tool call — completed_at + duration_ms
                  // get filled by the matching tool_call_completed event.
                  // ToolCallDetail.completed_at is typed `string` (locked
                  // shape from Phase 6 D-40 / types/api.ts); we synthesise
                  // an empty placeholder + 0 duration for the in-flight row
                  // so the cache stays well-formed. Render-side reads only
                  // happen on completed rows.
                  {
                    id: frame.data.tool_call_id,
                    tool_name: frame.data.tool_name,
                    args: frame.data.args,
                    result: null,
                    started_at: frame.data.started_at,
                    completed_at: "",
                    duration_ms: 0,
                    error: null,
                  } as ToolCallDetail,
                ],
              }
            : t,
        ),
      };
    }
    case "tool_call_completed": {
      return {
        ...cached,
        turns: cached.turns.map((t) =>
          t.id === frame.data.turn_id
            ? {
                ...t,
                tool_calls: t.tool_calls.map((tc) =>
                  tc.id === frame.data.tool_call_id
                    ? {
                        ...tc,
                        completed_at: frame.data.completed_at,
                        duration_ms: frame.data.duration_ms,
                        result: frame.data.result,
                        error: frame.data.error,
                      }
                    : tc,
                ),
              }
            : t,
        ),
      };
    }
    case "handoff": {
      // No cache shape change — admin sees handoff via the next turn's
      // agent_name pill (D-14).
      return cached;
    }
    case "user_message_added": {
      // 07.2-14: append user message to chatkit_items so the bubble appears
      // live in admin Conversation Detail without a REST refetch.
      // Idempotent on duplicate id (multiple subscriber connections / replay).
      const exists = cached.chatkit_items.some(
        (it) => it.id === frame.data.chatkit_item_id,
      );
      if (exists) return cached;
      return {
        ...cached,
        chatkit_items: [
          ...cached.chatkit_items,
          {
            id: frame.data.chatkit_item_id,
            role: "user",
            content: frame.data.data,
            created_at: frame.data.created_at,
          },
        ],
      };
    }
  }
}
