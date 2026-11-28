# ツールのバージョンと出典

確認日: 2026-11-29 (Asia/Seoul)

ecspresso の公式 [v3.0.0 リリース](https://github.com/kayac/ecspresso/releases/tag/v3.0.0)にある `checksums.txt` と、GitHub リリース資産 API が返す SHA256 値の一致を確認しました。ローカルでは Windows amd64 アーカイブの SHA256 を照合した後、実際のバイナリでレンダリングしました。Linux amd64 アーカイブの値も公式チェックサム一覧と照合しており、Linux 上の実行結果は GitHub Actions で確認します。

| ファイル | SHA256 |
|---|---|
| `ecspresso_3.0.0_windows_amd64.tar.gz` | `28bd657f562da91690530628d1c6085c09ee750e321bd7fc31a75b2d02b68fed` |
| `ecspresso_3.0.0_linux_amd64.tar.gz` | `7a66f09f72bbd3cb581763a7b22825438137ad8ee56d596321609ee364dd6b42` |

チェックサムは `toolchain.json` に保存しています。インストーラーはアーカイブ全体を展開せず、名前が完全に一致する実行ファイルだけを読み取り、`.tools/` に保存します。この作業では、リリースの Sigstore 署名までは検証していません。

| GitHub Action | 公式 v6 の参照から固定したコミット |
|---|---|
| `actions/checkout` | `d23441a48e516b6c34aea4fa41551a30e30af803` |
| `actions/setup-python` | `ece7cb06caefa5fff74198d8649806c4678c61a1` |

CI では Python 3.12 系を使用します。ツールを更新するときは、バージョン制約、チェックサム、実行スクリプト、サンプル定義、拒否テスト、この出典記録をまとめてレビューします。月次のレビューを推奨していますが、定期実行は設定していません。
