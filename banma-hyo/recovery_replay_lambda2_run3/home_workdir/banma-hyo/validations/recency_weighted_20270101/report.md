(t, a, b) => { if (!t.includes(a))
        throw new Error("missing: " + a.slice(0, 60)); return t.split(a).join(b); }
## 終了時の確認（追記）
- sha256: 147件すべて一致しました（CHECK_OK）。終了時の結果は protected_after.sha256 に保存し、開始時の protected_before.sha256 と同一であることを確認しました。
- 使用量: 開始時 25.4%、途中 25.7%、終了時 undefined%。
