import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.tsx";

const root = createRoot(document.getElementById("root")!);

if (
  import.meta.env.DEV &&
  new URLSearchParams(window.location.search).get("view") === "components"
) {
  document.title = "Component gallery | RevView/OMNI";
  void import("./gallery/Gallery").then(({ default: Gallery }) => {
    root.render(
      <StrictMode>
        <Gallery />
      </StrictMode>,
    );
  });
} else {
  root.render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
