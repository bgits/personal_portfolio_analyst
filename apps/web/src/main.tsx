import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles/tokens.css";
import "./styles/passive-replica.css";
import "./styles.css";
import "./styles/portfolio-picker.css";
import "./styles/disclosures.css";
import "./styles/frontier-candidates.css";
import "./styles/history-window.css";
import "./styles/what-if-mix.css";
import "./styles/smoothest-mix.css";
import "./styles/busy-states.css";
import "./styles/responsive.css";
import "./styles/accessibility.css";
import "./styles/print.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
