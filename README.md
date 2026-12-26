# text-search-compare

`doc/` のテキストを検索し、「ベクトルのみ」と「ベクトル + BM25」の結果を左右に並べて比較する検証用アプリ。

## 使い方

```sh
docker compose up -d --build
```

- Open WebUI: http://localhost:3100 (メッセージ欄に検索したい内容を入力する)
- 比較画面だけを開く場合: http://localhost:8300

初回は埋め込みモデル(約500MB)を取得する。停止は `docker compose down`。

文書は `doc/` に `.txt` か `.md` で置く。サブフォルダも対象。文字コードは UTF-8 と Shift_JIS に対応する。
追加・変更・削除は、画面の「doc/ を再取込」か API の再起動で反映される。最初から入っている12件は動作確認用の架空の社内文書なので、削除してよい。

`doc/` に新しく置いた文書は `.gitignore` により git の対象外になる。ただし、同梱サンプルを上書きした内容は対象になるため、別のファイル名で置くこと。

## 構成

| 場所 | 役割 |
|---|---|
| `openwebui/text_search_compare.py` | Open WebUI の Pipe 関数。入力を受けて比較画面をチャット内に埋め込む |
| `openwebui/provision.py` | 起動時に Pipe 関数を Open WebUI へ自動登録・更新する |
| `frontend/` | 比較画面 (TypeScript + Vite) |
| `search-api/` | 取り込みと検索 (Ubuntu 24.04 + Python + FastAPI) |

SQLite には本文、チャンク、ベクトル(BLOB)、BM25用の全文索引(FTS5)を保存する。

## 検索の仕組み

1. 文書を文の境界で約400文字のチャンクに分ける(80文字まで重複)。ファイル名も検索対象に含める。
2. **ベクトルのみ**: `cl-nagoya/ruri-v3-130m` のコサイン類似度を sqlite-vec で全件計算する。
3. **BM25**: Sudachi で形態素に分け、助詞などを除いた語を FTS5 の `bm25()` で採点する。複数語は OR 検索。
4. **ベクトル + BM25**: 両者の順位を RRF で統合する。`1/(60+ベクトル順位) + 重み/(60+BM25順位)`。同点は BM25 の順位が高い方を上にする。
5. ファイルごとに最上位のチャンクを代表として表示する。

結果を読むときの注意:

- コサイン類似度は無関係な文書でも0.75前後になる。絶対値ではなく順位と差を見る。
- RRF は順位だけを使う。文書が少ないと、1語だけ一致した文書でも BM25 1位になり大きく浮上する。
- BM25 は同義語を拾わない(「テレワーク」で「在宅勤務」は一致しない)。

## 設定

`compose.yaml` の search-api に `environment` で指定する。既定値は `search-api/app/config.py` を参照。

`EMBED_MODEL` / `QUERY_PREFIX` / `DOC_PREFIX` / `CHUNK_CHARS` / `CHUNK_OVERLAP` / `RRF_K`

モデルやチャンク設定を変えると、次の起動時に索引を全件作り直す。

## 注意

ログインなしで動かすため、ポートは 127.0.0.1 にだけ公開している。外部に公開しないこと。
