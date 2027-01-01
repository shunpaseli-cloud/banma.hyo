# ops-backup

ばん馬表の作業消失対策バックアップ（コード＋小さいテキスト出力）。
対象: /workspace/banma-hyo, /workspace/banma-v2-rebuild, /workspace/banma-moisture-state, /workspace/comment_brief
除外: node_modules, dist, venv, .git, 20MB以上のファイル, バイナリ, 秘密情報らしきファイル。
全量（バイナリ含む）はボット保存場所の banma-backup/ を参照。復元手順: /workspace/banma-hyo/ops/backup/restore.md
このブランチは main / gh-pages とは無関係。
