# ECS Fargate × ecspresso

ECS Fargate のタスク定義とサービス定義を、ecspresso と Jsonnet で管理するための学習用リポジトリです。設定をレンダリングして読み比べながら、ネットワーク、IAM ロール、コンテナ権限、ログ、デプロイ設定の関係を確認します。

AWS には接続せず、サンプルのアカウント・ネットワーク・イメージだけを使います。`desiredCount` は **0** です。

## 確認すること

- タスク定義とサービス定義に、それぞれ何を書くか
- タスク実行ロールとアプリケーションのタスクロールをどう分けるか
- プライベートサブネット、ALB、ロググループをどの定義から参照するか
- 非 root、読み取り専用 rootfs、一時ボリュームをどう組み合わせるか
- 設定変更を実際の CLI とローカルテストでどう確認するか

## 想定する構成

以下は設計上の構成図です。AWS リソースは作成しません。

```mermaid
flowchart LR
    Client["HTTPS クライアント"] -.-> ALB["ALB / ターゲットグループ\n基盤インフラ側で用意"]
    subgraph VPC["想定する VPC"]
      subgraph Private["異なる AZ のプライベートサブネット 2 個"]
        Service["ECS Fargate サービス\ndesiredCount = 0"]
        Task["タスク定義\n0.25 vCPU / 512 MiB\n非 root · 読み取り専用 rootfs"]
      end
      ALB -. "TCP 8080" .-> Service
      Service -. "参照する定義" .-> Task
      Task -. "stdout / stderr" .-> Logs["CloudWatch Logs\n事前作成 · 保持期間 14 日を想定"]
    end
    Source["Jsonnet + サンプル入力"] --> Render["ecspresso render"]
    Render --> Check["ポリシー検査・テスト"]
    Check --> Preview["ローカル JSON"]
```

サブネットが実在するか、ルートテーブルがプライベートか、AZ が分かれているかは確認していません。基盤側に求める条件は[基盤インフラとアプリイメージの契約](docs/base-infrastructure-contract.md)にまとめています。

## 手元で確認する

Windows または Linux の amd64 環境と Python 3.12 以上を使います。追加の Python パッケージは不要です。初回は公式バイナリのダウンロードにインターネット接続が必要です。

```text
python scripts/install_ecspresso.py
python scripts/render_and_check.py
python -m unittest discover -s tests -v
```

インストーラーは ecspresso 3.0.0 を `.tools/` に保存し、アーカイブの SHA256 を `toolchain.json` と照合します。レンダリングには実際の ecspresso CLI を使い、生成された定義をポリシーで検査します。

結果は次の 2 ファイルです。`.tools/` と `build/` は Git の管理対象外です。

- `build/task-definition.json`
- `build/service-definition.json`

既存の ecspresso 3.0.0 を使う場合は、パスを指定できます。

```text
python scripts/render_and_check.py --ecspresso /absolute/path/to/ecspresso
```

実行スクリプトは、ユーザーの AWS 認証情報・プロファイル・ウェブ ID・コンテナ認証情報の取得先・ecspresso の環境変数を子プロセスに引き継ぎません。一時ホームと空の AWS 設定ファイルを使い、メタデータへのアクセスを無効にします。呼び出す CLI コマンドは `version`、`render taskdef`、`render servicedef` だけです。

## 設定のメモ

| 設定 | 意図と確認事項 |
|---|---|
| `desiredCount = 0` | タスクの実行を要求せずに定義を読む。この値だけで AWS 操作や周辺リソースの費用を防げるわけではない |
| `example.invalid/study-api` と 0 の識別子 | 実環境の値を混ぜずに確認するための固定サンプル。ポリシー検査は実際の値を拒否する |
| 256 CPU / 512 MiB | AWS がサポートする小さな Linux Fargate の組み合わせ。実アプリに適したサイズかは未検証 |
| プライベートサブネット / パブリック IP 無効 | ALB 経由の接続を想定。ECR・Logs などへの経路は基盤インフラ側で用意する |
| 非 root / 読み取り専用 rootfs | 書き込み先は一時的な `/tmp` ボリューム。アプリがこの制約で動くことは別途確認が必要 |
| ローリングデプロイ / circuit breaker | 失敗時のロールバック設定を表現。実際の動作は試していない |
| non-blocking ログ / 1 MiB バッファ | ログ転送の遅延でアプリを停止させない選択。バッファが埋まるとログが失われる可能性がある |
| ALB の `/healthz` 確認 | アプリとターゲットグループ側の契約。イメージに curl・wget があるとは仮定しない |

設定項目は AWS の [Fargate の要件](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-tasks-services.html)と[ログ設定](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_LogConfiguration.html)、[ecspresso v3.0.0 の公式文書](https://github.com/kayac/ecspresso/tree/v3.0.0)を参照しています。

## Terraform との分担

| 基盤側で管理するもの | ecspresso で記述するもの |
|---|---|
| VPC、サブネット、ルーティング、セキュリティグループ | 提供されたネットワークの参照 |
| ECS クラスター、ECR、ALB、ターゲットグループ | タスク定義、サービスのデプロイ設定 |
| IAM ロール・権限、ロググループ・保持期間 | ロール ARN、ロググループ名の参照 |

このリポジトリは基盤インフラを作成せず、Terraform の状態も読みません。同じ ECS サービス属性を複数のツールで変更しないよう、実際の構成では管理主体を決める必要があります。IAM の学習用設定は [terraform-aws-iam-module](https://github.com/justkimama/terraform-aws-iam-module) で別途扱っています。

## ファイルと検証

```text
ecs/                     共通のサンプル入力、タスク定義、サービス定義
scripts/                 公式ツールのインストール、レンダリング、ポリシー検査
tests/                   正常な定義と危険な変更の拒否テスト
docs/                    前提条件、設計メモ、ツールの出典
.github/workflows/       AWS に接続しないレンダリング CI
```

Windows amd64 / Python 3.12 / ecspresso 3.0.0 で、両定義のレンダリングと **24 件のテスト成功**を確認しています。テストは、タスク数の増加、パブリック IP、実際のアカウント・イメージ、root 実行、シークレット、権限追加、ログ送信先の変更などを拒否します。CI も同じコマンドを使い、読み取り権限だけで実行します。AWS 認証・OIDC・AWS への参照・デプロイ処理は含みません。

検証できるのは Jsonnet の評価と定義の構造・ポリシーです。AWS API による受け付け、イメージ実行、通信経路、IAM 評価、ヘルスチェック、デプロイやロールバックの動作は未検証です。サンプルイメージは取得・実行できません。`desiredCount = 0` は設定値であり、デプロイ防止の仕組みではありません。

## 次に確かめたいこと

- アプリイメージが非 root・読み取り専用 rootfs・30 秒以内の終了に対応できるか
- プライベートサブネットから ECR と Logs に接続するには何が必要か
- ALB のヘルスチェックとデプロイ失敗判定がどう関係するか
- non-blocking ログのバッファとメモリ使用量をどう決めるか

設計の判断は [ADR](docs/adr/0001-offline-rendering.md)、バージョンとチェックサムは[出典記録](docs/toolchain-provenance.md)に記載しています。

## 補足

設定・文書・テストの作成に AI を補助的に利用しています。学習用のサンプルであり、実運用の履歴を示すものではありません。クラウド費用を発生させずに確認するため、検証手順はレンダリングとローカルテストに限定しています。
