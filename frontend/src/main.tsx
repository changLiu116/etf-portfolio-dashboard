import ReactDOM from "react-dom/client";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-700.css";
import "@fontsource/pixelify-sans/latin-500.css";
import "@fontsource/pixelify-sans/latin-600.css";
import "@fontsource/pixelify-sans/latin-700.css";
import App from "./App";
import LoadingMark from "./LoadingMark";
import { authConfigured, authEnabled, completeSignIn, currentAccessToken, signIn } from "./auth";
import { getSessionRole } from "./api";
import { useEffect, useState } from "react";
import "./styles.css";

function AuthGate() {
  const [state, setState] = useState<"checking" | "signed-in" | "signed-out" | "error">("checking");
  const [role, setRole] = useState<"owner" | "visitor">("owner");
  useEffect(() => {
    (async () => {
      if (!authEnabled) { setRole("owner"); setState("signed-in"); return; }
      if (!authConfigured) { setState("error"); return; }
      if (window.location.pathname === "/auth/callback/") await completeSignIn();
      if (!(await currentAccessToken())) { setState("signed-out"); return; }
      setRole(await getSessionRole());
      setState("signed-in");
    })().catch(() => setState("error"));
  }, []);
  if (state === "signed-in") return <App role={role} />;
  if (state === "checking") return <main className="auth-gate"><LoadingMark /></main>;
  return <main className="auth-gate"><div className="auth-card pixel-frame"><h1>Foliolo</h1><p>{state === "error" ? authConfigured ? "Sign-in could not be completed. Please try again." : "Sign-in is not configured for this deployment." : "Sign in or create an account to explore Foliolo. Visitor accounts expire after 7 days of inactivity."}</p>{authConfigured && <button className="pixel-frame auth-button" type="button" onClick={() => void signIn()}>Sign in / Sign up</button>}</div></main>;
}

ReactDOM.createRoot(document.getElementById("root")!).render(<AuthGate />);
