export class HttpError extends Error {
  constructor(readonly status: number) {
    super();
  }
}

export async function request(
  path: string,
  signal: AbortSignal,
  post?: { csrf: string; ids?: string[] },
) {
  const response = await fetch("/api/" + path, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
    cache: "no-store",
    credentials: "same-origin",
    mode: "same-origin",
    redirect: "error",
    ...(post && {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": post.csrf,
      },
      body: JSON.stringify({ ids: post.ids }),
    }),
  });
  if (!response.ok) throw new HttpError(response.status);
  return response;
}

export async function media(
  path: string,
  signal: AbortSignal,
  post?: { csrf: string; ids: string[] },
) {
  const response = await request(path, signal, post);
  const blob = await response.blob();
  const size = response.headers.get("content-length");
  if (
    !blob.size ||
    blob.type !== (post ? "application/zip" : "image/jpeg") ||
    (size !== null &&
      !response.headers.has("content-encoding") &&
      Number(size) !== blob.size)
  )
    throw new Error();
  return blob;
}

export async function list(signal: AbortSignal) {
  const { photos } = await (await request("photos", signal)).json();
  if (!Array.isArray(photos)) throw new Error();
  const ids = photos.map((item) => {
    if (typeof item?.id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(item.id))
      throw new Error();
    return item.id as string;
  });
  if (new Set(ids).size !== ids.length) throw new Error();
  return ids;
}
