import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";

type ErrorBoundaryState = { error: Error | null; componentStack: string };

class AppErrorBoundary extends React.Component<React.PropsWithChildren, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null, componentStack: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error, componentStack: "" };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    this.setState({ componentStack: info.componentStack ?? "" });
    console.error("FLEXY AI render failure", error, error.stack, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <main style={{
          minHeight: "100vh",
          padding: "32px 22px",
          background: "#090b12",
          color: "#f4f5fb",
          fontFamily: "system-ui, sans-serif",
        }}>
          <p style={{ color: "#a99bff", letterSpacing: ".14em", fontSize: 11 }}>FLEXY AI / RECOVERY</p>
          <h1 style={{ fontSize: 26 }}>The screen could not load</h1>
          <p style={{ color: "#c4c8d8", lineHeight: 1.6 }}>
            FLEXY caught an app rendering error instead of showing a blank screen.
            Your account data has not been cleared.
          </p>
          <pre style={{
            whiteSpace: "pre-wrap",
            overflowWrap: "anywhere",
            padding: 14,
            borderRadius: 10,
            background: "#171a29",
            color: "#ffb4c0",
            fontSize: 12,
          }}>{this.state.error.message || "Unknown rendering error"}</pre>
          <details style={{ margin: "16px 0", color: "#c4c8d8" }}>
            <summary style={{ cursor: "pointer", padding: "8px 0" }}>Technical error details</summary>
            <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontSize: 10, color: "#c4c8d8" }}>
              {this.state.error.stack || "No JavaScript stack was provided."}
              {"\\n\\nReact component stack:\\n"}
              {this.state.componentStack || "No React component stack was provided."}
            </pre>
          </details>
          <button
            type="button"
            onClick={() => window.location.reload()}
            style={{ padding: "13px 18px", borderRadius: 10, border: 0, fontWeight: 700 }}
          >
            Reload FLEXY AI
          </button>
        </main>
      );
    }
    return this.props.children;
  }
}

const root = document.getElementById("root");
if (root) {
  ReactDOM.createRoot(root).render(
    <React.StrictMode>
      <AppErrorBoundary><App /></AppErrorBoundary>
    </React.StrictMode>,
  );
} else {
  console.error("FLEXY AI could not find the root app element.");
}

if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js").catch((error: unknown) => {
      console.error("FLEXY AI app-shell registration failed", error);
    });
  });
}
