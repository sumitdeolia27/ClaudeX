// Thin client for the Studio API. Every write carries the header the server
// requires, so a cross-site page cannot trigger a run.

const HEADERS = { "X-ClaudeX-Client": "studio" };

export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

async function request(method, path, body) {
  const init = { method, headers: { ...HEADERS } };
  if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(path, init);
  } catch {
    throw new ApiError(0, "The Studio server is not answering. Is `python -m claudex web` still running?");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data.error || `Request failed (${res.status})`);
  return data;
}

export const api = {
  health: () => request("GET", "/api/health"),
  setup: () => request("GET", "/api/setup"),
  probe: () => request("POST", "/api/setup/probe", {}),
  models: () => request("GET", "/api/models"),
  phases: () => request("GET", "/api/phases"),
  runs: () => request("GET", "/api/runs"),
  createRun: (body) => request("POST", "/api/runs", body),
  run: (slug) => request("GET", `/api/runs/${slug}`),
  phase: (slug, id) => request("GET", `/api/runs/${slug}/phases/${id}`),
  doc: (slug, name) => request("GET", `/api/runs/${slug}/docs/${name}`),
  product: (slug) => request("GET", `/api/runs/${slug}/product`),
  productFile: (slug, path) => request("GET", `/api/runs/${slug}/product/file?path=${encodeURIComponent(path)}`),
  jobs: (slug) => request("GET", `/api/runs/${slug}/jobs`),
  startJob: (slug, action, options) => request("POST", `/api/runs/${slug}/jobs`, { action, options }),
  job: (id) => request("GET", `/api/jobs/${id}`),
  cancel: (id) => request("POST", `/api/jobs/${id}/cancel`, {}),
};

// Live log over Server-Sent Events. Returns a function that closes the stream.
export function streamJob(id, { onLog, onEnd, onJob } = {}) {
  const source = new EventSource(`/api/jobs/${id}/events`);
  source.addEventListener("job", (e) => onJob && onJob(JSON.parse(e.data)));
  source.addEventListener("log", (e) => onLog && onLog(JSON.parse(e.data)));
  source.addEventListener("end", (e) => {
    source.close();
    onEnd && onEnd(JSON.parse(e.data));
  });
  source.onerror = () => {
    // The browser reconnects on its own and resumes from Last-Event-ID.
    // A job that no longer exists (server restarted) closes for good.
    if (source.readyState === EventSource.CLOSED) onEnd && onEnd(null);
  };
  return () => source.close();
}
