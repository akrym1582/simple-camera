import { useState, useEffect, useRef, useCallback } from "react";
import { createRoot } from "react-dom/client";
import {
  Camera,
  Wifi,
  WifiOff,
  LoaderCircle,
  RefreshCw,
  ArrowRight,
} from "lucide-react";
import { HttpError, request } from "./api";
import { Gallery } from "./Gallery";
import "./style.css";

type State = "checking" | "idle" | "pending" | "registered" | "offline";
function App() {
  const [state, set] = useState<State>("checking");
  const [notice, message] = useState("");
  const [busy, lock] = useState(false);
  const csrf = useRef("");
  const waiting = useRef(false);
  const current = useRef<AbortController | null>(null);
  const reset = useCallback((next: State, note = "") => {
    current.current?.abort();
    csrf.current = "";
    message(note);
    set(next);
    lock(false);
  }, []);
  const failure = useCallback((error: unknown) => {
    if (error instanceof HttpError && [401, 403].includes(error.status))
      reset("checking", "登録を確認してください");
    else reset("offline");
  }, []);
  const check = useCallback(
    async (pair = false) => {
      current.current?.abort();
      const controller = new AbortController();
      current.current = controller;
      const { signal } = controller;
      try {
        if (pair) lock(true);
        const result = await (
          await request(
            pair ? "pair" : "pair/status",
            signal,
            pair ? { csrf: csrf.current } : undefined,
          )
        ).json();
        if (signal.aborted) return;
        if (pair) {
          if (result.state !== "pending") throw new Error();
          waiting.current = true;
          message("");
          set("pending");
        } else {
          if (
            !["idle", "pending", "registered"].includes(result.state) ||
            typeof result.csrf !== "string" ||
            !result.csrf
          )
            throw new Error();
          csrf.current = result.csrf;
          if (result.state === "idle" && waiting.current)
            message("承認の期限が切れました。もう一度登録してください。");
          waiting.current = result.state === "pending";
          set(result.state);
        }
      } catch (e) {
        if (signal.aborted) return;
        if (pair && e instanceof HttpError && [409, 429].includes(e.status))
          message(
            "別の登録が進行中か、再試行が早すぎます。少し待ってください。",
          );
        else if (pair) failure(e);
        else reset("offline");
      } finally {
        if (!signal.aborted) lock(false);
      }
    },
    [failure, reset],
  );
  useEffect(() => {
    if (state === "checking") void check();
    if (state === "pending" || state === "registered") {
      let cancelled = false;
      let timer: number;
      function schedule() {
        timer = window.setTimeout(
          async () => {
            await check();
            if (!cancelled) schedule();
          },
          state === "pending" ? 1200 : 10000,
        );
      }
      schedule();
      return () => {
        cancelled = true;
        clearTimeout(timer);
      };
    }
  }, [state, check]);
  useEffect(() => {
    const hide = () => reset("offline");
    const show = () => reset("checking");
    const visibility = () => (document.hidden ? hide() : show());
    window.addEventListener("offline", hide);
    window.addEventListener("online", show);
    window.addEventListener("pagehide", hide);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      window.removeEventListener("offline", hide);
      window.removeEventListener("online", show);
      window.removeEventListener("pagehide", hide);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [reset]);
  const offline = state === "offline";
  return (
    <main>
      <header>
        <b>
          <Camera size={26} />
          KidsCam
        </b>
        <span>
          {offline ? <WifiOff /> : <Wifi />}
          {offline ? "未接続" : state === "checking" ? "確認中" : "接続中"}
        </span>
      </header>
      {state === "registered" ? (
        <Gallery csrf={csrf} failure={failure} />
      ) : (
        <section className="welcome" aria-live="polite">
          <div className="camera" aria-hidden="true">
            <i />
            <div />
            <em />
          </div>
          {state === "checking" ? (
            <LoaderCircle className="spin" />
          ) : offline ? (
            <>
              <h1>接続が切れました</h1>
              <p>
                カメラの Wi-Fi
                に接続し直してください。中断した保存は、再接続後にやり直してください。
              </p>
              <button className="primary" onClick={() => reset("checking")}>
                <RefreshCw />
                再接続
              </button>
            </>
          ) : state === "pending" ? (
            <>
              <h1>カメラで承認してください</h1>
              <p>
                30 秒以内にシャッターを 2 秒以上
                <br />
                長押しして、離してください。
              </p>
              <strong>
                <LoaderCircle className="spin" />
                承認を待っています
              </strong>
            </>
          ) : (
            <>
              <h1>写真を見てみよう</h1>
              <p>
                このスマホを登録すると、カメラの写真を見たり、保存したりできます。
              </p>
              <button
                className="primary"
                disabled={busy}
                onClick={() => check(true)}
              >
                このスマホを登録
                <ArrowRight />
              </button>
              <p role="status">{notice}</p>
            </>
          )}
        </section>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
