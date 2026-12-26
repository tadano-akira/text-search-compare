import { getDocument, getStatus, reindex, search, type Hit, type SearchResponse } from "./api";

function byId<T extends HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) throw new Error(`#${id} がありません`);
  return element as T;
}

const form = byId<HTMLFormElement>("form");
const input = byId<HTMLInputElement>("q");
const limit = byId<HTMLSelectElement>("limit");
const weight = byId<HTMLSelectElement>("weight");
const reindexButton = byId<HTMLButtonElement>("reindex");
const statusLine = byId("status");
const results = byId("results");

function el(tag: string, className = "", ...children: (string | Node)[]): HTMLElement {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

function setStatus(message: string, isError = false): void {
  statusLine.textContent = message;
  statusLine.classList.toggle("error", isError);
}

function errorMessage(e: unknown): string {
  return e instanceof TypeError ? "検索APIに接続できません" : e instanceof Error ? e.message : String(e);
}

/** API の位置はコードポイント単位なので、UTF-16 の slice ではなく配列で切る */
function passage(hit: Hit): HTMLElement {
  const chars = Array.from(hit.text);
  const node = el("p", "passage");
  let cursor = 0;
  for (const [start, end] of hit.highlights) {
    node.append(chars.slice(cursor, start).join(""), el("mark", "", chars.slice(start, end).join("")));
    cursor = end;
  }
  node.append(chars.slice(cursor).join(""));
  return node;
}

function fullText(hit: Hit): HTMLElement {
  const body = el("div", "full", "読み込み中…");
  const details = el("details", "", el("summary", "", "全文を表示"), body) as HTMLDetailsElement;
  let loaded = false;
  details.addEventListener("toggle", async () => {
    if (!details.open || loaded) return;
    loaded = true;
    try {
      body.textContent = (await getDocument(hit.document_id)).content;
    } catch (e) {
      loaded = false;
      body.textContent = errorMessage(e);
    }
  });
  return details;
}

function vectorItem(hit: Hit): HTMLElement {
  return el(
    "li",
    "",
    el("div", "head", el("span", "rank", String(hit.rank)), el("span", "path", hit.path)),
    el("p", "scores", `コサイン類似度 ${hit.vector_score.toFixed(3)}`),
    passage(hit),
    fullText(hit),
  );
}

function movement(hit: Hit, vectorHits: Hit[]): HTMLElement {
  const before = vectorHits.find((v) => v.document_id === hit.document_id)?.rank;
  if (before === undefined) return el("span", "move changed", "左は圏外");
  if (before === hit.rank) return el("span", "move", "左と同順位");
  return el("span", "move changed", `左の${before}位から${before > hit.rank ? "↑" : "↓"}`);
}

function hybridItem(hit: Hit, vectorHits: Hit[]): HTMLElement {
  const bm25 =
    hit.bm25_rank === null || hit.bm25_score === null
      ? "BM25 一致語なし"
      : `BM25 ${hit.bm25_rank}位 (${hit.bm25_score.toFixed(2)})`;
  return el(
    "li",
    "",
    el(
      "div",
      "head",
      el("span", "rank", String(hit.rank)),
      el("span", "path", hit.path),
      movement(hit, vectorHits),
    ),
    el(
      "p",
      "scores",
      `統合スコア ${hit.score.toFixed(4)} ／ ベクトル ${hit.vector_rank}位 (${hit.vector_score.toFixed(3)}) ／ ${bm25}`,
    ),
    passage(hit),
    fullText(hit),
  );
}

function render(data: SearchResponse): void {
  const column = (title: string, note: string, items: HTMLElement[]) =>
    el("section", "", el("h2", "", title), el("p", "note", note), el("ol", "", ...items));
  results.replaceChildren(
    column("ベクトルのみ", "意味の近さだけで順位付け", data.vector.map(vectorItem)),
    column(
      "ベクトル + BM25",
      "意味の近さと語の一致の順位を統合 (内訳の順位はチャンク単位)",
      data.hybrid.map((h) => hybridItem(h, data.vector)),
    ),
  );
  results.hidden = false;
}

let latest = 0;

async function runSearch(): Promise<void> {
  const q = input.value.trim();
  if (!q) return;
  const id = ++latest;
  setStatus("検索中…");
  try {
    const data = await search(q, limit.value, weight.value);
    if (id !== latest) return; // 後から出した検索を優先する
    render(data);
    const terms = data.terms.length ? data.terms.join("、") : "なし";
    const noHit = data.bm25_hits === 0 ? "。一致する語がないため右列はベクトルのみと同じ順位です" : "";
    setStatus(
      data.vector.length === 0
        ? "検索対象の文書がありません。doc/ に .txt か .md を置いて再取込してください"
        : `BM25の検索語: ${terms}${noHit}`,
    );
  } catch (e) {
    if (id === latest) setStatus(errorMessage(e), true);
  }
}

async function showCounts(): Promise<void> {
  try {
    const s = await getStatus();
    setStatus(`${s.documents}文書 / ${s.chunks}チャンクが検索対象 (モデル: ${s.model})`);
  } catch (e) {
    setStatus(errorMessage(e), true);
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  void runSearch();
});
for (const select of [limit, weight]) select.addEventListener("change", () => void runSearch());

reindexButton.addEventListener("click", async () => {
  reindexButton.disabled = true;
  setStatus("doc/ を取り込み中…");
  try {
    const r = await reindex();
    const failed = r.errors.map((e) => `${e.path} (${e.message})`).join("、");
    const summary = `取込完了: 追加${r.added} 更新${r.updated} 削除${r.deleted} 変更なし${r.unchanged}`;
    setStatus(failed ? `${summary}。失敗: ${failed}` : summary, failed !== "");
  } catch (e) {
    setStatus(errorMessage(e), true);
  } finally {
    reindexButton.disabled = false;
  }
});

// Open WebUI の iframe に内容の高さを伝える
new ResizeObserver(() => {
  const height = Math.ceil(byId("app").getBoundingClientRect().height);
  window.parent.postMessage({ type: "iframe:height", height }, "*");
}).observe(byId("app"));

input.value = new URLSearchParams(location.search).get("q") ?? "";
void (input.value.trim() ? runSearch() : showCounts());
