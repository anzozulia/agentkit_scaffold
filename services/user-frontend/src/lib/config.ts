const required = (name: string, value: string | undefined): string => {
  if (value === undefined) {
    throw new Error(
      `Missing required env var: ${name}. Check .env / VITE_BACKEND_URL + VITE_CHATKIT_DOMAIN_KEY.`,
    );
  }
  return value;
};

// Empty string => same-origin (relative URLs). Vite dev-server proxies /api/* to backend.
export const AGENTKIT_BACKEND_URL = required(
  "VITE_BACKEND_URL",
  import.meta.env.VITE_BACKEND_URL,
);
export const AGENTKIT_CHATKIT_DOMAIN_KEY = required(
  "VITE_CHATKIT_DOMAIN_KEY",
  import.meta.env.VITE_CHATKIT_DOMAIN_KEY,
);
export const AGENTKIT_CHATKIT_API_URL = `${AGENTKIT_BACKEND_URL}/api/chatkit`;
export const AGENTKIT_SESSION_API_URL = `${AGENTKIT_BACKEND_URL}/api/chatkit/session`;
