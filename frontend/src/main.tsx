import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.tsx";
import { withoutProviderTokens } from "./auth/session";

const cleanUrl = withoutProviderTokens(window.location.href);
if (cleanUrl !== null) window.history.replaceState(null, "", cleanUrl);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
