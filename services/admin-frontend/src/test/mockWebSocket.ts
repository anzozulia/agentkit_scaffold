// Test harness for hooks/components that open WebSocket connections.
// Captures every `new WebSocket(url, protocols)` call and exposes a way
// to push frames into the most recently constructed instance.
//
// Usage in a test file:
//   import { installMockWebSocket, getLastMockSocket } from "../../test/mockWebSocket";
//   beforeEach(() => installMockWebSocket());
//   afterEach(() => uninstallMockWebSocket());

type Listener = (ev: { data?: string; code?: number; reason?: string }) => void;

export class MockWebSocket {
  static instances: MockWebSocket[] = [];
  readonly url: string;
  readonly protocols: string | string[] | undefined;
  readyState: number = 0; // CONNECTING
  onopen: Listener | null = null;
  onclose: Listener | null = null;
  onerror: Listener | null = null;
  onmessage: Listener | null = null;
  closed = false;

  constructor(url: string, protocols?: string | string[]) {
    this.url = url;
    this.protocols = protocols;
    MockWebSocket.instances.push(this);
  }

  send(_data: string) {
    /* no-op for now */
  }
  close(code?: number, reason?: string) {
    this.closed = true;
    this.readyState = 3; // CLOSED
    this.onclose?.({ code: code ?? 1000, reason: reason ?? "" });
  }

  /** Test helper: simulate an `open` event. */
  dispatchOpen() {
    this.readyState = 1; // OPEN
    this.onopen?.({});
  }

  /** Test helper: simulate a frame arriving from the server. */
  dispatchMessage(frame: unknown) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }

  /** Test helper: simulate the server closing the connection. */
  dispatchClose(code = 1006, reason = "abnormal") {
    this.readyState = 3;
    this.onclose?.({ code, reason });
  }
}

let originalWebSocket: typeof WebSocket | undefined;

export function installMockWebSocket(): void {
  originalWebSocket = globalThis.WebSocket;
  (globalThis as unknown as { WebSocket: typeof MockWebSocket }).WebSocket =
    MockWebSocket;
  MockWebSocket.instances = [];
}

export function uninstallMockWebSocket(): void {
  if (originalWebSocket) {
    globalThis.WebSocket = originalWebSocket;
  }
  MockWebSocket.instances = [];
}

export function getLastMockSocket(): MockWebSocket {
  const last = MockWebSocket.instances.at(-1);
  if (!last) throw new Error("No MockWebSocket has been constructed yet");
  return last;
}
