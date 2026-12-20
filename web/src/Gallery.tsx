import {
  useState,
  useEffect,
  useRef,
  useCallback,
  type RefObject,
} from "react";
import {
  Check,
  Download,
  X,
  ImageOff,
  Images,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";
import { HttpError, list, media } from "./api";

type Failure = (error: unknown) => void;
function Thumb({ id, n, fail }: { id: string; n: number; fail: Failure }) {
  const el = useRef<HTMLSpanElement>(null);
  const [url, set] = useState("");
  const [broken, mark] = useState(false);
  useEffect(() => {
    let controller: AbortController | undefined;
    let src = "";
    function release() {
      controller?.abort();
      URL.revokeObjectURL(src);
      set("");
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        release();
        if (!entry.isIntersecting) return;
        controller = new AbortController();
        const { signal } = controller;
        media("photos/" + id + "/thumb", signal)
          .then((data) => {
            if (!signal.aborted) {
              src = URL.createObjectURL(data);
              set(src);
            }
          })
          .catch((e) => {
            if (signal.aborted) return;
            if (e instanceof HttpError && [401, 403].includes(e.status))
              fail(e);
            else mark(true);
          });
      },
      { rootMargin: "150px" },
    );
    observer.observe(el.current!);
    return () => {
      observer.disconnect();
      release();
    };
  }, [id, fail]);
  return (
    <span ref={el}>
      {broken ? (
        <ImageOff aria-label="プレビューなし" />
      ) : url ? (
        <img alt={"写真 " + n} src={url} onError={() => mark(true)} />
      ) : null}
    </span>
  );
}

export function Gallery({
  csrf,
  failure,
}: {
  csrf: RefObject<string>;
  failure: Failure;
}) {
  const [ids, show] = useState<string[]>();
  const [selected, select] = useState<string[]>([]);
  const [preview, view] = useState<{ url: string; blob: Blob; n: number }>();
  const [busy, lock] = useState(false);
  const [message, say] = useState("");
  const [limit, more] = useState(36);
  const dialog = useRef<HTMLDialogElement>(null);
  const active = useRef<AbortController | null>(null);
  const pending = useRef(new Set<string>());
  const load = useCallback(async () => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    show(undefined);
    select([]);
    more(36);
    say("");
    try {
      const items = await list(controller.signal);
      if (!controller.signal.aborted) show(items);
    } catch (e) {
      if (!controller.signal.aborted) failure(e);
    }
  }, [failure]);
  useEffect(() => {
    void load();
    const links = pending.current;
    return () => {
      active.current?.abort();
      links.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [load]);
  useEffect(() => {
    if (preview) {
      dialog.current?.showModal();
      return () => URL.revokeObjectURL(preview.url);
    }
  }, [preview]);
  function save(blob: Blob, name: string) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    pending.current.add(a.href);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(a.href);
      pending.current.delete(a.href);
    }, 10000);
  }
  async function transfer(n?: number) {
    if (!ids || busy) return;
    lock(true);
    say("");
    const signal = active.current!.signal;
    try {
      if (n === undefined) {
        const zip = await media("export", signal, {
          csrf: csrf.current,
          ids: selected,
        });
        if (!signal.aborted) save(zip, "KidsCam.zip");
      } else {
        const blob = await media("photos/" + ids[n] + "/file", signal);
        if (!signal.aborted)
          view({ blob, url: URL.createObjectURL(blob), n: n + 1 });
      }
    } catch (e) {
      if (!signal.aborted) failure(e);
    } finally {
      if (!signal.aborted) lock(false);
    }
  }
  const count = selected.length;
  return (
    <>
      <div className="title">
        <h1>
          写真<span>{ids?.length}</span>
        </h1>
        <button aria-label="更新" disabled={busy} onClick={load}>
          <RefreshCw />
        </button>
      </div>
      {!ids ? (
        <LoaderCircle className="spin" />
      ) : !ids.length ? (
        <section className="welcome">
          <Images size={56} />
          <h2>写真はまだありません</h2>
          <p>カメラで撮影したら、更新してください。</p>
        </section>
      ) : (
        <>
          <p className="hint">タップで拡大 · 右上の丸で選択（最大20枚）</p>
          <div className="grid">
            {ids.slice(0, limit).map((id, i) => {
              const checked = selected.includes(id);
              return (
                <div className={checked ? "chosen" : ""} key={id}>
                  <button
                    className="photo"
                    disabled={busy}
                    aria-label={"写真 " + (i + 1) + " を拡大"}
                    onClick={() => transfer(i)}
                  >
                    <Thumb id={id} n={i + 1} fail={failure} />
                  </button>
                  <button
                    className="tick"
                    aria-label={"写真 " + (i + 1) + " を選択"}
                    aria-pressed={checked}
                    disabled={busy || (!checked && count >= 20)}
                    onClick={() =>
                      select(
                        checked
                          ? selected.filter((v) => v !== id)
                          : [...selected, id],
                      )
                    }
                  >
                    <i>{checked && <Check />}</i>
                  </button>
                </div>
              );
            })}
          </div>
          {ids.length > limit && (
            <button className="more" onClick={() => more(limit + 36)}>
              もっと見る
            </button>
          )}
        </>
      )}
      {message && <p role="alert">{message}</p>}
      {busy ? (
        <footer role="status">
          <LoaderCircle className="spin" />
          転送中…
        </footer>
      ) : (
        count > 0 && (
          <footer>
            <button onClick={() => select([])}>選択解除</button>
            <button className="primary" onClick={() => transfer()}>
              <Download />
              {count}枚を ZIP 保存
            </button>
          </footer>
        )
      )}
      {preview && (
        <dialog
          ref={dialog}
          aria-label="拡大表示"
          onClose={() => view(undefined)}
        >
          <nav>
            写真 {preview.n} / {ids?.length}
            <button aria-label="閉じる" onClick={() => dialog.current?.close()}>
              <X />
            </button>
          </nav>
          <img
            src={preview.url}
            alt="拡大写真"
            onError={() => {
              view(undefined);
              say("この写真を表示できません。");
            }}
          />
          <button
            className="primary"
            onClick={() => save(preview.blob, "KidsCam-" + preview.n + ".jpg")}
          >
            <Download />
            原寸で保存
          </button>
        </dialog>
      )}
    </>
  );
}
