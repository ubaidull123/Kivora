/**
 * Which Clerk component /auth renders, and why.
 *
 * This lives outside the component so it can be reasoned about (and tested)
 * without a browser: getting it wrong unmounts a sign-up that is waiting for
 * its verification code.
 */

export type AuthMode = "signup" | "signin";

export const MODE_STORAGE_KEY = "kivora.auth.mode";

/**
 * The only hashes that mean "switch component". Clerk uses hash routing
 * itself (#/verify-email-address, #/sso-callback, …), so any other hash has
 * to be left alone: treating those as "not #signup" would replace the pending
 * sign-up with a fresh sign-in and lose the code the user was about to enter.
 */
export function authHashMode(hash: string): AuthMode | null {
  const normalized = hash.replace(/\/+$/, "");
  if (normalized === "#signup") return "signup";
  if (normalized === "#signin") return "signin";
  return null;
}

export interface AuthModeSources {
  hash: string;
  /** `?mode=` — the desktop wizard asks for sign-up explicitly. */
  requested: string | null;
  /** Remembered for this tab, so a reload does not swap components. */
  stored: string | null;
}

export function resolveAuthMode({
  hash,
  requested,
  stored,
}: AuthModeSources): AuthMode {
  const fromHash = authHashMode(hash);
  if (fromHash) return fromHash;
  if (requested === "signup" || requested === "signin") return requested;
  if (stored === "signup" || stored === "signin") return stored;
  return "signin";
}
