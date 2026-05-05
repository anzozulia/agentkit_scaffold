import { Bot } from "lucide-react";

type Size = "sm" | "lg";

export default function BrandMark({ size = "sm" }: { size?: Size }) {
  const iconClass = size === "lg" ? "w-8 h-8" : "w-5 h-5";
  const textClass =
    size === "lg"
      ? "text-3xl font-semibold leading-tight"
      : "text-base font-semibold leading-tight";
  return (
    <div className="flex items-center gap-2">
      <Bot className={`${iconClass} text-sky-500`} aria-hidden />
      <span className={textClass}>AgentKit</span>
    </div>
  );
}
