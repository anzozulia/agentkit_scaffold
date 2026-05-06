/** Decode the JWT payload claims WITHOUT signature verification.
 *  Used for proactive expiry redirect; the server is the auth authority.
 *
 *  Phase 3 D-09 locks server-side as the only auth authority — this
 *  helper is FE-side convenience to avoid a server round-trip on every
 *  navigation when we already know the token is expired. The backend
 *  re-validates every request, so a tampered/forged payload here can't
 *  grant access; the worst case is a UI that briefly renders a protected
 *  route before being kicked out by the next API 401.
 */
export function decodeJwt(
  token: string,
):
  | { sub?: string; email?: string; exp?: number; iat?: number }
  | null {
  try {
    const [, payloadB64] = token.split(".");
    if (!payloadB64) return null;
    const json = atob(payloadB64.replace(/-/g, "+").replace(/_/g, "/"));
    return JSON.parse(json);
  } catch {
    return null;
  }
}
