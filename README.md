# ecspresso Portfolio Lab

**ECS Fargate のデプロイ定義をコードで管理し、クラウドに接続せずにレビューする個人検証用プロジェクトです。**

ecspresso · Jsonnet · ECS Fargate · Python 3.12 · GitHub Actions

実行ロールとアプリケーションロールの分離、プライベートネットワーク、ローリングデプロイ、ログ、コンテナ権限を、ひとつの小さなサービス定義で表現します。アカウント・ネットワーク・イメージには明示的なサンプル値を使い、`desiredCount` は常に **0** としています。実際のデプロイ・運用実績を示すものではなく、**AI の支援を受けて作成した個人ポートフォリオ**です。

## このリポジトリで確認できること

| 観点 | 実装と検証 |
|---|---|
| デプロイ定義の再現性 | ecspresso 3.0.0、固定したリリースチェックサム、共通の Jsonnet 入力 |
| アプリケーションの実行権限 | Fargate、タスクロールと実行ロールの分離、非 root ユーザー、読み取り専用のルートファイルシステム |
| ネットワークと可用性 | 2 つのプライベートサブネットを想定した定義、パブリック IP 無効化、ALB 連携、デプロイ失敗時のロールバック設定 |
| レビュー可能な変更 | 実際の CLI によるレンダリング、Python のポリシー検査、危険な変更を拒否する 24 件のテスト |

## アーキテクチャ

以下は**設計上の構成図**です。このリポジトリでは AWS リソースを作成しません。

```mermaid
flowchart LR
    Client["HTTPS クライアント"] -.-> ALB["ALB / ターゲットグループ\n基盤インフラ側の責任"]
    subgraph VPC["設計上の VPC · 作成対象外"]
      subgraph Private["プライベートサブネット 2 個 · 異なる AZ を想定"]
        Service["ECS Fargate サービス\ndesiredCount = 0"]
        Task["タスク定義\n0.25 vCPU / 512 MiB\n非 root · 読み取り専用 rootfs"]
      end
      ALB -. "8080 · ALB のセキュリティグループからのみ許可" .-> Service
      Service -. "将来利用する定義" .-> Task
      Task -. "stdout / stderr" .-> Logs["CloudWatch Logs\n事前作成 · 保持期間 14 日の契約"]
    end
    Jsonnet["Jsonnet + サンプル入力"] --> Render["ecspresso render"]
    Render --> Policy["ポリシー検査 + 拒否テスト"]
    Policy --> Preview["ローカル JSON プレビュー"]
```

サブネット ID の存在、プライベートなルーティング、AZ の分離は確認していません。これらは[基盤インフラとの契約](docs/base-infrastructure-contract.md)に記載した、今後の検証項目です。

## クイックスタート

Windows または Linux の amd64 環境と、Python 3.12 以上が必要です。追加の Python パッケージは使いません。初回のインストールには、GitHub から公式バイナリを取得するためのインターネット接続が必要です。

```text
python scripts/install_ecspresso.py
python scripts/render_and_check.py
python -m unittest discover -s tests -v
```

最初のコマンドは ecspresso 3.0.0 を `.tools/` にインストールし、ダウンロードしたアーカイブの SHA256 を `toolchain.json` と照合します。次のコマンドは実際の ecspresso でタスク・サービス定義をレンダリングし、ポリシーを検査します。結果は `build/task-definition.json` と `build/service-definition.json` に保存します。どちらのディレクトリも Git の管理対象外です。

既存の CLI を使う場合は、バージョンが正確に 3.0.0 であることを確認してパスを指定できます。

```text
python scripts/render_and_check.py --ecspresso /absolute/path/to/ecspresso
```

レンダリング用の実行スクリプトは、ユーザーの AWS 認証情報・プロファイル・ウェブ ID・コンテナ認証情報の取得先・ecspresso の環境変数設定を子プロセスに引き継ぎません。一時ホームディレクトリと空の AWS 設定ファイルを使い、メタデータへのアクセスを無効にします。このプロジェクトで呼び出すのは `render taskdef` と `render servicedef` だけです。`deploy`、`verify`、`diff`、`run`、AWS を参照するプラグインは検証手順に含めません。

## 設計判断

| 決定 | 理由と制約 |
|---|---|
| タスク数の初期値は 0 | デプロイ設定をレビューし、タスクの実行を要求しない。この値だけで AWS 操作そのものを防げるわけではない |
| `.invalid` のイメージと 0 で埋めた識別子 | 実環境の値の混入を避けるため、ポリシー検査でサンプル値だけを許可 |
| 256 CPU / 512 MiB | AWS がサポートする小さな Linux Fargate の組み合わせ。実アプリの負荷やメモリ要件への適合は未検証 |
| プライベートサブネット / パブリック IP 無効 | タスクを直接公開しない設計。ECR・Logs などへの接続経路は基盤インフラ側の責任 |
| 非 root / 読み取り専用 rootfs / capability 削除 | コンテナの実行権限を絞り、書き込み先を一時的な `/tmp` ボリュームに限定 |
| ローリングデプロイ + circuit breaker | タスクや ALB の正常性確認に失敗した場合のロールバックを設定。実際のデプロイ動作は未検証 |
| non-blocking ログ / 1 MiB バッファ | ログ転送の遅延でアプリを停止させない選択。バッファが埋まるとログが失われる可能性があり、スループットの検証が必要 |
| ALB のヘルスチェック契約 | イメージに curl・wget があるとは仮定しない。`/healthz` の 200 応答は、今後のアプリとターゲットグループに求める契約 |

AWS の [Fargate の要件](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-tasks-services.html)と[ログ設定](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_LogConfiguration.html)を基に構成しています。ecspresso のコマンドとファイル形式は[公式 v3.0.0 ドキュメント](https://github.com/kayac/ecspresso/tree/v3.0.0)を参照しています。

## Terraform と ecspresso の責任分担

このリポジトリはアプリケーションのデプロイ定義を扱います。VPC や IAM を ecspresso で作成する構成ではありません。

| 基盤インフラ用ツール（Terraform/CDK など） | この ecspresso プロジェクト |
|---|---|
| VPC、サブネット、ルーティング、エンドポイント | 提供されたサブネット・セキュリティグループを参照 |
| ECS クラスター、ECR、ALB とターゲットグループ | タスク定義、サービスのデプロイ設定 |
| IAM ロール・権限、ロググループ・保持期間 | ロール ARN とロググループを参照 |
| TLS、DNS、認証、状態管理、コスト管理 | イメージダイジェスト、ポート、実行権限、ロールバック方針 |

実環境では、同じ ECS サービスの属性を 2 つのツールが同時に管理しないよう、管理主体を決める必要があります。ここでは基盤インフラを実装せず、Terraform の状態も参照しません。関連する個人 IAM 検証は [terraform-aws-iam-module](https://github.com/justkimama/terraform-aws-iam-module) で別途扱います。

## 構成と検証

```text
ecs/                     サンプル入力とタスク・サービス定義の Jsonnet
scripts/                 公式ツールのインストール、レンダリング、ポリシー検査
tests/                   正常な契約と危険な変更の拒否テスト
docs/                    基盤インフラとの契約、ADR、ツールの出典
.github/workflows/       AWS に接続しないレンダリング CI
```

CI は読み取り権限でチェックアウトし、バージョンを固定したツールをインストールした後、レンダリングと同じ 24 件のテストを実行します。AWS 認証情報、OIDC、デプロイ処理、定期実行は使いません。テストでは、タスク数の増加、パブリック IP、実際のアカウント・イメージ、root 実行、シークレットの入力、権限拡大、ログ送信先の変更などを拒否します。

ローカルの Windows amd64 / Python 3.12 / ecspresso 3.0.0 環境で、両定義のレンダリングと**24 件のテスト成功**を確認しました。GitHub Actions 上の Linux 実行結果は、各コミットのワークフロー履歴で確認できます。

## 検証範囲と今後の課題

確認できたのは、Jsonnet の評価と ECS 定義の構造・ポリシー検査です。AWS API による受け付け、イメージの実行、実際のネットワーク経路、IAM の評価、ヘルスチェック、デプロイの成功・ロールバック・運用時の可用性は検証していません。サンプルイメージは取得・実行できません。`desiredCount = 0` は設定値であり、デプロイを防止する仕組みではありません。検証スクリプトを迂回して別のコマンドを実行しないでください。

今後は、アプリイメージの契約テスト、ネットワーク・IAM 契約の静的検証、変更レビューの改善など、説明可能な単位で取り組みます。週 1 回の意味のある変更と PR レビュー、月 1 回のツール・設計レビューを基本とします。AI の支援内容と検証の限界を継続して記録し、このプロジェクトを会社業務や実際の運用経験として紹介しません。

設計の背景は [ADR](docs/adr/0001-render-only-portfolio.md)、ツールのバージョンとチェックサムは[出典記録](docs/toolchain-provenance.md)にまとめています。
