// Phase 7.1 Gap 4 regression — Vitest assertion that index.html
// loads the ChatKit web-component runtime from OpenAI's CDN.
//
// The user-FE renders <openai-chatkit> via @openai/chatkit-react,
// but those React bindings only call customElements.get(...). The
// actual customElements.define("openai-chatkit", …) lives on a
// separate CDN-hosted script. Without the script tag the React
// component renders an unknown empty element — UAT blocker.
//
// This test reads index.html from disk so a future agent stripping
// the script tag during a fork-template clean-up fails loudly.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// ESM-compatible __dirname — package.json sets "type": "module" so
// the CJS-style __dirname global is not available.
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// From src/test/__tests__/ go up 3 levels to user-frontend root.
const INDEX_HTML_PATH = path.resolve(__dirname, "../../../index.html");
const CDN_SUBSTRING = "cdn.platform.openai.com/deployments/chatkit/chatkit.js";

describe("user-frontend index.html ChatKit runtime", () => {
  it("loads the ChatKit web-component runtime via CDN script", () => {
    const html = fs.readFileSync(INDEX_HTML_PATH, "utf-8");
    expect(html).toContain(CDN_SUBSTRING);
  });

  it("places the CDN script inside <head> (not <body>)", () => {
    const html = fs.readFileSync(INDEX_HTML_PATH, "utf-8");
    const headEndIdx = html.indexOf("</head>");
    const cdnIdx = html.indexOf(CDN_SUBSTRING);
    expect(headEndIdx).toBeGreaterThan(-1);
    expect(cdnIdx).toBeGreaterThan(-1);
    expect(cdnIdx).toBeLessThan(headEndIdx);
  });
});
