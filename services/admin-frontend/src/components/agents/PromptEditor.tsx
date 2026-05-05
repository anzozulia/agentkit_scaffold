// services/admin-frontend/src/components/agents/PromptEditor.tsx
//
// CodeMirror 6 markdown-highlighted editor (Phase 7 D-17).
// Line numbers ON; spaces only (indentWithTab=false); autocompletion OFF
// per D-17 ("visual noise"). Word-wrap is the markdown lang's default.
//
// XSS posture: CodeMirror renders content inside its own DOM tree as
// text + markdown tokens; no dangerouslySetInnerHTML. Defense-in-depth
// against T-07-13-01 (XSS via prompt instructions) — admin-trusted
// content but rendered text-only as a hard guarantee.

import CodeMirror from "@uiw/react-codemirror";
import { markdown } from "@codemirror/lang-markdown";
import { EditorView } from "@codemirror/view";

const cmTheme = EditorView.theme({
  "&": { fontSize: "14px", fontFamily: "ui-monospace, monospace" },
  ".cm-content": { padding: "12px 0" },
  ".cm-gutters": { backgroundColor: "transparent", border: "none" },
});

type Props = {
  value: string;
  onChange: (next: string) => void;
};

export default function PromptEditor({ value, onChange }: Props) {
  return (
    <div className="rounded-lg border border-gray-300 dark:border-gray-700 overflow-hidden bg-white dark:bg-gray-dark">
      <CodeMirror
        value={value}
        height="320px"
        extensions={[markdown(), cmTheme]}
        basicSetup={{
          lineNumbers: true,
          highlightActiveLine: true,
          foldGutter: false,
          bracketMatching: true,
          autocompletion: false,
        }}
        onChange={(v) => onChange(v)}
        indentWithTab={false}
      />
    </div>
  );
}
