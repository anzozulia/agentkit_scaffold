// services/admin-frontend/src/types/api.ts
//
// Hand-written TypeScript types mirroring services/backend/app/api/admin/schemas.py.
// Phase 7 D-08 / CONTEXT.md "Out of Scope": no codegen.
// When editing, also update the matching Pydantic model.

// ---- Auth (Phase 3 D-10) ----
export type LoginRequest = { email: string; password: string };
export type LoginResponse = { access_token: string; expires_at: number };
export type AdminMeResponse = {
  id: string;
  email: string;
  created_at: string;
  last_login_at: string | null;
};

// ---- Conversations (Phase 6 D-26..D-30, D-40) ----
export type ConversationStatus = "active" | "ended";

export type ToolCallDetail = {
  id: string;
  tool_name: string;
  args: Record<string, unknown>;
  result: Record<string, unknown> | null;
  started_at: string;
  completed_at: string;
  duration_ms: number;
  error: string | null;
};

export type TurnDetail = {
  id: string;
  agent_name: string;
  role: string;
  content: string;
  started_at: string;
  completed_at: string | null;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  reasoning_tokens: number | null;
  model: string | null;
  error: string | null;
  tool_calls: ToolCallDetail[];
};

export type ChatKitItemSummary = {
  id: string;
  role: string;
  content: Record<string, unknown>;
  created_at: string;
};

export type ConversationSummary = {
  id: string;
  user_name: string;
  customer_id: string;          // Phase 7.3 D-17 (UUID as string)
  is_new_customer: boolean;     // Phase 7.3 D-16 / D-18
  created_at: string;
  last_activity_at: string;
  ended_at: string | null;
  title: string | null;
  status: ConversationStatus;
  total_turns: number;
  total_tool_calls: number;
  total_input_tokens: number | null;
  total_output_tokens: number | null;
  total_tokens: number | null;
  agents_involved: string[];
};

export type ConversationDetailResponse = {
  conversation: ConversationSummary;
  turns: TurnDetail[];
  chatkit_items: ChatKitItemSummary[];
};

export type ConversationListItem = {
  id: string;
  user_name: string;
  customer_id: string;          // Phase 7.3 D-17
  is_new_customer: boolean;     // Phase 7.3 D-18
  created_at: string;
  last_activity_at: string;
  ended_at: string | null;
  status: ConversationStatus;
  total_turns: number;
  total_tool_calls: number;
  agents: string[];
};

export type ConversationListResponse = {
  items: ConversationListItem[];
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
};

// ---- Agents (Phase 6 D-42..D-44) ----
export type AgentConfigResponse = {
  key: string;
  display_name: string;
  role: string;
  model: string;
  instructions: string;
  updated_at: string;
  updated_by_admin_id: string | null;
};
export type AgentConfigUpdateRequest = {
  model?: string;
  instructions?: string;
};
export type AvailableModelsResponse = { available_models: string[] };

// ---- Stats (Phase 6 D-31..D-34, extended in 07-08 with kpi_sparklines) ----
export type KpiMetric = {
  current: number | null;
  previous: number | null;
  delta_pct: number | null;
};
export type VolumeBucket = { t: string; count: number };
// SparklineBucket distinct from VolumeBucket: value is float|null (Pitfall F /
// percentile_cont + AVG aggregations) vs VolumeBucket's int count.
// Mirrors services/backend/app/api/admin/schemas.py SparklineBucket.
export type SparklineBucket = { t: string; value: number | null };
// 6 D-24 series — backend mirror of services/backend/app/api/admin/schemas.py
// KpiSparklines model. Required after Phase 7 plan 07-08 (was optional in 07-06).
export type KpiSparklines = {
  total_conversations: SparklineBucket[];
  total_messages: SparklineBucket[];
  avg_messages_per_conversation: SparklineBucket[];
  avg_duration_ms: SparklineBucket[];
  p50_turn_latency_ms: SparklineBucket[];
  p95_turn_latency_ms: SparklineBucket[];
};
export type LatencyByAgent = {
  agent: string;
  p50_ms: number | null;
  p95_ms: number | null;
};
export type LatencyByTool = {
  tool: string;
  p50_ms: number | null;
  p95_ms: number | null;
};
export type ToolUsageRow = { tool: string; count: number; error_count: number };
export type StatsKpis = {
  total_conversations: KpiMetric;
  total_messages: KpiMetric;
  avg_messages_per_conversation: KpiMetric;
  avg_duration_ms: KpiMetric;
  p50_turn_latency_ms: KpiMetric;
  p95_turn_latency_ms: KpiMetric;
};
export type StatsOverviewResponse = {
  range: { from: string; to: string; granularity: "hour" | "day" };
  kpis: StatsKpis;
  volume: { buckets: VolumeBucket[] };
  latency: {
    turn: {
      p50_ms: number | null;
      p95_ms: number | null;
      by_agent: LatencyByAgent[];
    };
    tool_call: {
      p50_ms: number | null;
      p95_ms: number | null;
      by_tool: LatencyByTool[];
    };
  };
  tool_usage: { by_tool: ToolUsageRow[] };
  durations: {
    avg_ms: number | null;
    p50_ms: number | null;
    p95_ms: number | null;
  };
  comparison_period: { from: string; to: string };
  /** Required after Phase 7 plan 07-08 (D-24). */
  kpi_sparklines: KpiSparklines;
};

// ---- WebSocket envelope (Phase 6 D-36) ----
export type WsFrame =
  | {
      seq: number;
      server_ts: string;
      type: "snapshot";
      data: ConversationDetailResponse;
    }
  | {
      seq: number;
      server_ts: string;
      type: "turn_started";
      data: {
        turn_id: string;
        agent_name: string;
        started_at: string;
        model: string | null;
        role: string;
      };
    }
  | {
      seq: number;
      server_ts: string;
      type: "turn_completed";
      data: {
        turn_id: string;
        completed_at: string;
        duration_ms: number;
        input_tokens: number | null;
        output_tokens: number | null;
        total_tokens: number | null;
        reasoning_tokens: number | null;
        content: string;
        error: string | null;
      };
    }
  | {
      seq: number;
      server_ts: string;
      type: "tool_call_started";
      data: {
        turn_id: string;
        tool_call_id: string;
        tool_name: string;
        args: Record<string, unknown>;
        started_at: string;
      };
    }
  | {
      seq: number;
      server_ts: string;
      type: "tool_call_completed";
      data: {
        turn_id: string;
        tool_call_id: string;
        completed_at: string;
        duration_ms: number;
        result: Record<string, unknown> | null;
        error: string | null;
      };
    }
  | {
      seq: number;
      server_ts: string;
      type: "handoff";
      data: { from_agent: string; to_agent: string; turn_id: string };
    }
  | {
      // 07.2-14: user message added to chatkit_items, lets admin Conversation
      // Detail render user bubbles live without a REST refetch.
      seq: number;
      server_ts: string;
      type: "user_message_added";
      data: {
        conversation_id: string;
        chatkit_item_id: string;
        created_at: string;
        data: Record<string, unknown>;
      };
    }
  | {
      seq: number;
      server_ts: string;
      type: "ping";
      data: Record<string, never>;
    };
