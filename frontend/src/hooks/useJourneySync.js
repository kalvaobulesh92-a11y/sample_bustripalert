import { useEffect, useRef, useState } from "react";
import { getStoredTokens } from "../services/api";

export function useJourneySync({ journeyId = null, onEvent, pollIntervalMs = 4000, enabled = true }) {
  const [wsConnected, setWsConnected] = useState(false);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!enabled) return;
    const tokens = getStoredTokens();
    const token = tokens?.access;
    if (!token) return;

    const wsBase =
      import.meta.env.VITE_WS_BASE_URL ||
      `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws`;

    const wsUrl = journeyId
      ? `${wsBase}/journey/${journeyId}/?token=${encodeURIComponent(token)}`
      : `${wsBase}/notifications/?token=${encodeURIComponent(token)}`;

    let ws;
    let closedByCleanup = false;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = (msg) => {
        try {
          const payload = JSON.parse(msg.data);
          onEventRef.current?.(payload);
        } catch {
          // ignore malformed messages
        }
      };
    } catch {
      setWsConnected(false);
    }

    const pollTimer = setInterval(() => {
      // Polling fallback always triggers a gentle refresh when WebSockets are unavailable or as safety sync
      onEventRef.current?.({ type: "poll_tick" });
    }, pollIntervalMs);

    return () => {
      closedByCleanup = true;
      clearInterval(pollTimer);
      if (ws && !closedByCleanup) ws.close();
      try {
        ws?.close();
      } catch {
        // ignore
      }
    };
  }, [journeyId, pollIntervalMs, enabled]);

  return { wsConnected };
}
