import React, {useEffect, useState} from "react";
import {createQueue} from "./queue.mjs";

// Demo transport: fails twice, then confirms. Replace with fetch() in real use;
// the idempotency key is sent as a header so server-side dedupe can work.
let failuresLeft = 2;
const queue = createQueue({
  send: async ({value, key}) => {
    const res = await fetch("/api/settings", {
      method: "PUT",
      headers: {"Content-Type": "application/json", "Idempotency-Key": key},
      body: JSON.stringify({value}),
    }).catch(() => null);
    if (!res || res.status >= 500) throw new Error("transient");
    if (res.status === 422) { const e = new Error("invalid"); e.permanent = true; throw e; }
    return value;
  },
});
queue.seed("theme", "light");

export default function App() {
  const [state, setState] = useState(queue.snapshot());
  useEffect(() => queue.subscribe(setState), []);
  const theme = state.theme ?? {value: "light", status: "idle"};
  const toggle = () =>
    queue.mutate("theme", theme.value === "light" ? "dark" : "light").catch(() => {});
  return (
    <main style={{fontFamily: "system-ui", maxWidth: 480, margin: "2rem auto", padding: 16}}>
      <h1>Settings</h1>
      <p>Theme: <strong>{theme.value}</strong> ({theme.status}
        {theme.attempts ? `, retry ${theme.attempts}` : ""})</p>
      <button onClick={toggle}>Toggle theme</button>
      <p>Optimistic update, same-key retries, rollback on permanent failure.</p>
    </main>
  );
}
