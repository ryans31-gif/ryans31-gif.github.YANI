import { useEffect, useState } from "react";

import { getSystemHealth } from "../api/get-system-health";

type RequestState =
  | { state: "checking"; label: "Checking API" }
  | { state: "available"; label: string }
  | { state: "unavailable"; label: "API unavailable" };

const initialState: RequestState = {
  state: "checking",
  label: "Checking API",
};

export function SystemStatus() {
  const [requestState, setRequestState] = useState<RequestState>(initialState);

  useEffect(() => {
    const controller = new AbortController();

    void getSystemHealth(controller.signal)
      .then((health) => {
        setRequestState({ state: "available", label: `API: ${health.status}` });
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }

        setRequestState({ state: "unavailable", label: "API unavailable" });
      });

    return () => {
      controller.abort();
    };
  }, []);

  return (
    <div
      className="system-status"
      data-state={requestState.state}
      role="status"
      aria-live="polite"
    >
      <span className="system-status__indicator" aria-hidden="true" />
      <span>{requestState.label}</span>
    </div>
  );
}
