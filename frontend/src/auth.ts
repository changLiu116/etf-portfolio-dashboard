import { UserManager, WebStorageStateStore } from "oidc-client-ts";

const poolId = import.meta.env.VITE_COGNITO_USER_POOL_ID;
const clientId = import.meta.env.VITE_COGNITO_APP_CLIENT_ID;
const loginDomain = import.meta.env.VITE_COGNITO_LOGIN_DOMAIN;
export const authConfigured = Boolean(poolId && clientId && loginDomain);
export const authEnabled = import.meta.env.PROD || authConfigured;

const manager = authConfigured ? new UserManager({
  authority: `https://cognito-idp.us-east-2.amazonaws.com/${poolId}`,
  client_id: clientId,
  redirect_uri: `${window.location.origin}/auth/callback/`,
  post_logout_redirect_uri: `${window.location.origin}/home/`,
  response_type: "code",
  scope: "openid email",
  userStore: new WebStorageStateStore({ store: window.sessionStorage }),
  automaticSilentRenew: false,
}) : null;

export async function completeSignIn(): Promise<void> {
  if (!manager) return;
  await manager.signinRedirectCallback();
  window.history.replaceState(null, "", "/home/");
}

export async function currentAccessToken(): Promise<string | null> {
  if (!manager) return null;
  const user = await manager.getUser();
  return user && !user.expired ? user.access_token : null;
}

export async function signIn(): Promise<void> {
  await manager?.signinRedirect();
}

export async function signOut(): Promise<void> {
  if (!manager) return;
  await manager.removeUser();
  const url = new URL("/logout", loginDomain);
  url.searchParams.set("client_id", clientId);
  url.searchParams.set("logout_uri", `${window.location.origin}/home/`);
  window.location.assign(url.toString());
}
