// services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx
//
// Phase 7 07-12 — adds IntersectionObserver-based auto-scroll on top of
// 07-11's static render path. When the user is at (or near) the bottom
// of the chat history, new messages auto-scroll into view; when scrolled
// up, the JumpToLatestPill (D-15) appears at bottom-centre and clicking
// it scrolls back to the latest.
//
// Pattern: 07-PATTERNS §"ChatHistoryCard.tsx" lines 793-829 +
// RESEARCH §4 lines 1037-1083 (IntersectionObserver root = scroll
// container, threshold 0, rootMargin "100px" so we treat anything
// within 100px of the anchor as "at bottom").
//
// Empty-state copy (D-31 / UI-SPEC §"Empty states" line 199) preserved
// verbatim from 07-11: "Conversation hasn't started." /
// "Waiting for the first message."

import { useEffect, useRef, useState } from "react";
import EmptyState from "../shared/EmptyState";
import JumpToLatestPill from "./JumpToLatestPill";
import MessageBubble, { type Message } from "./MessageBubble";

type Props = {
  messages: Message[];
};

export default function ChatHistoryCard({ messages }: Props) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const bottomAnchorRef = useRef<HTMLDivElement>(null);
  const [isAtBottom, setIsAtBottom] = useState(true);
  const lastCountRef = useRef(messages.length);
  const hasInitialScrolledRef = useRef(false);

  // Watch the bottom anchor — set isAtBottom when within 100px of bottom.
  useEffect(() => {
    const anchor = bottomAnchorRef.current;
    if (!anchor || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      ([entry]) => setIsAtBottom(entry.isIntersecting),
      { root: scrollContainerRef.current, threshold: 0, rootMargin: "100px" },
    );
    observer.observe(anchor);
    return () => observer.disconnect();
  }, []);

  // 260506-wub hotfix: jump to bottom the first time messages become
  // non-empty so opening an existing conversation lands at the latest
  // message instead of the top. The auto-scroll-on-new-message effect
  // below only fires when `messages.length > lastCountRef.current`, which
  // is FALSE on a cache hit / synchronous snapshot (lengths are equal at
  // first paint).
  useEffect(() => {
    if (
      !hasInitialScrolledRef.current &&
      messages.length > 0 &&
      bottomAnchorRef.current
    ) {
      bottomAnchorRef.current.scrollIntoView({ behavior: "instant" });
      hasInitialScrolledRef.current = true;
    }
  }, [messages.length]);

  // Auto-scroll on new message ONLY when user is at bottom (D-15).
  useEffect(() => {
    if (
      messages.length > lastCountRef.current &&
      isAtBottom &&
      bottomAnchorRef.current
    ) {
      bottomAnchorRef.current.scrollIntoView({ behavior: "smooth" });
    }
    lastCountRef.current = messages.length;
  }, [messages.length, isAtBottom]);

  const jumpToLatest = () => {
    bottomAnchorRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  if (messages.length === 0) {
    return (
      <div className="rounded-2xl bg-white dark:bg-gray-dark min-h-0 h-full flex items-center justify-center">
        <EmptyState
          heading="Conversation hasn't started."
          message="Waiting for the first message."
        />
      </div>
    );
  }
  return (
    <div className="relative rounded-2xl bg-white dark:bg-gray-dark min-h-0 h-full overflow-hidden">
      <div
        ref={scrollContainerRef}
        className="h-full overflow-y-auto p-6 space-y-4"
      >
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        <div ref={bottomAnchorRef} className="h-1" />
      </div>
      {!isAtBottom && <JumpToLatestPill onClick={jumpToLatest} />}
    </div>
  );
}
