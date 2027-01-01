# ばん馬表 バックアップの復元手順

作成: 2027年1月1日（ラムダ）。対象は環境の作り直しで作業ファイルが消えた場合の復元。

## バックアップの置き場所

1. ボット保存場所（環境の作り直しでも残る）
   - 最新の写し: `/cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/latest/<元のフォルダ名>/...`
   - 日時つき書庫: `/cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/snapshots/YYYYMMDD-HHMM.tar.gz`（新しい14個を保持）
   - 記録: `.../banma-backup/manifest-YYYYMMDD-HHMMSS.json` と `.../banma-backup/latest/MANIFEST.json`
   - 対象: `/workspace/banma-hyo`、`/workspace/banma-v2-rebuild`、`/workspace/banma-moisture-state`、`/workspace/comment_brief`
   - 除外: `node_modules`、`.git`、`frontend/dist`、100MBを超える単体ファイル（manifest の `skipped_over_100mb` に記録）
   - `latest/` は追加のみ。元から消えたファイルも `latest/` には残る。
   - 保存場所は1ファイル100MBまで。日時つき書庫が95MBを超えると `YYYYMMDD-HHMM.tar.gz.part00`、`.part01` … に分割して置く。戻すときは `cat YYYYMMDD-HHMM.tar.gz.part* > YYYYMMDD-HHMM.tar.gz` でつなぐ。
   - `banma-v2-rebuild/venv`（約1.6万ファイル）は、保存場所への書き込みが1ファイル約0.2秒かかるため、`latest/banma-v2-rebuild/_venv_archive/venv.tar.gz.partNN` にまとめて置く（100MB超の `catboost/_catboost.so` は除く）。戻すときは `cat latest/banma-v2-rebuild/_venv_archive/venv.tar.gz.part* > venv.tar.gz && tar -xzf venv.tar.gz -C /workspace/banma-v2-rebuild`。venv は `pip` で作り直すこともできる。
   - 保存場所はシンボリックリンクを置けないため、リンクは manifest の `symlinks` に記録してある（ファイルへのリンクは中身をコピー）。
2. GitHub ブランチ `ops-backup`（https://github.com/shunpaseli-cloud/banma.hyo/tree/ops-backup ）
   - コードと小さいテキスト出力（20MB未満）だけ。`node_modules`、`dist`、`venv`、バイナリ（pkl、cbm など）は入っていない。
   - 作業用クローン: `/workspace/banma-hyo-backup-git`

## 保存場所から戻す

既存ファイルを上書きしないよう、まず別名のフォルダに展開してから必要なものだけ戻す。

```bash
# 最新の写しを確認
ls /cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/latest/

# 別名フォルダへ丸ごとコピー（/workspace 側へ）
mkdir -p /workspace/banma-restore-$(date +%Y%m%d-%H%M)
cp -a /cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/latest/. /workspace/banma-restore-$(date +%Y%m%d-%H%M)/

# 日時つき書庫から戻す場合
tar -tzf /cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/snapshots/<YYYYMMDD-HHMM>.tar.gz | head
mkdir -p /workspace/banma-restore-snap && tar -xzf /cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup/snapshots/<YYYYMMDD-HHMM>.tar.gz -C /workspace/banma-restore-snap
```

元の場所が空いているときだけ、確認後に戻す（既にあるファイルは上書きしない）:

```bash
cp -a --update=none /workspace/banma-restore-XXXX/latest/banma-hyo /workspace/   # 例
```

`cp --update=none` が使えない cp では `cp -a -n` を使う。

## GitHub ブランチから戻す

```bash
git clone --branch ops-backup --single-branch https://github.com/shunpaseli-cloud/banma.hyo.git /workspace/banma-restore-git
ls /workspace/banma-restore-git   # banma-hyo/ banma-v2-rebuild/ banma-moisture-state/ comment_brief/
```

アプリ本体の履歴（.git）は main から取り直す:

```bash
git clone https://github.com/shunpaseli-cloud/banma.hyo.git /workspace/banma-hyo/app
cd /workspace/banma-hyo/app/frontend && npm ci
```

## 復元後の確認

保護モデル3ファイルの sha256 が次で始まることを確かめる（このファイルは変更しない）。

```bash
cd /workspace/banma-hyo/app/frontend/src/data
sha256sum learned_model.json learned_model_y_signals_p9.json learned_model_rain.json
# learned_model.json              e657cd39...
# learned_model_y_signals_p9.json 5194e13b...
# learned_model_rain.json         470165d1...
```

## バックアップを取り直す

```bash
bash /workspace/banma-hyo/ops/backup/backup.sh
```

最後に1行のJSON要約を出す。git の認証が使えないときは保存場所へのバックアップだけ行い、git は `skipped` と記録する。
