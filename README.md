# ecspresso Portfolio Lab

**ECS Fargate의 배포 정의를 코드로 관리하고, 클라우드 연결 없이 검토하는 개인 인프라 실습입니다.**

ecspresso · Jsonnet · ECS Fargate · Python 3.12 · GitHub Actions

실행 역할과 애플리케이션 역할의 분리, 프라이빗 네트워크, 롤링 배포, 로그 및 컨테이너 권한을 작은 서비스 정의 하나로 설명합니다. 모든 계정·네트워크·이미지는 명시적인 예시 값이며 `desiredCount`는 항상 **0**입니다. 실제 배포·운영 실적을 나타내지 않는 **AI 지원 개인 포트폴리오**입니다.

## 이 저장소에서 확인할 수 있는 것

| 관심사 | 코드와 검증 |
|---|---|
| 배포 정의의 재현성 | ecspresso 3.0.0, 고정된 릴리스 체크섬, 공통 Jsonnet 입력 |
| 애플리케이션 실행 경계 | Fargate, 별도 태스크·실행 역할, non-root 사용자, 읽기 전용 루트 파일시스템 |
| 네트워크와 가용성 | 두 프라이빗 서브넷 예시, public IP 비활성화, ALB 연결, 배포 실패 시 롤백 |
| 검토 가능한 변경 | 실제 CLI 렌더링, Python 정책 검사, 위험한 변경을 거부하는 24개 테스트 |

## 아키텍처

아래는 **설계도**입니다. 이 저장소에서 AWS 리소스를 만들지 않습니다.

```mermaid
flowchart LR
    Client["HTTPS 클라이언트"] -.-> ALB["ALB / 대상 그룹\n기반 인프라 책임"]
    subgraph VPC["개념상 VPC · 생성하지 않음"]
      subgraph Private["프라이빗 서브넷 2개 · 서로 다른 AZ 가정"]
        Service["ECS Fargate 서비스\ndesiredCount = 0"]
        Task["태스크 정의\n0.25 vCPU / 512 MiB\nnon-root · read-only rootfs"]
      end
      ALB -. "8080 · ALB 보안 그룹에서만 허용" .-> Service
      Service -. "향후 사용하는 정의" .-> Task
      Task -. "stdout / stderr" .-> Logs["CloudWatch Logs\n사전 생성 · 보존 14일 계약"]
    end
    Jsonnet["Jsonnet + 예시 입력"] --> Render["ecspresso render"]
    Render --> Policy["정책 검사 + 거부 테스트"]
    Policy --> Preview["로컬 JSON 미리보기"]
```

서브넷 ID가 존재하는지, 프라이빗 라우팅인지, 서로 다른 AZ인지 확인하지 않습니다. 해당 조건은 [기반 인프라 계약](docs/base-infrastructure-contract.md)에 기록한 후속 검증 사항입니다.

## 빠르게 확인하기

Windows 또는 Linux amd64, Python 3.12 이상이 필요합니다. 추가 Python 패키지는 없습니다. 첫 설치에는 GitHub의 공식 바이너리를 받기 위한 인터넷 연결이 필요합니다.

```text
python scripts/install_ecspresso.py
python scripts/render_and_check.py
python -m unittest discover -s tests -v
```

첫 명령은 `.tools/`에 ecspresso 3.0.0을 설치하고, 다운로드한 압축 파일의 SHA256을 `toolchain.json`과 대조합니다. 두 번째 명령은 실제 ecspresso로 태스크·서비스를 렌더링한 뒤 정책을 검사합니다. 결과는 `build/task-definition.json`과 `build/service-definition.json`에 저장됩니다. 두 디렉터리는 Git에서 제외합니다.

기존 CLI를 사용하려면 버전이 정확히 3.0.0인 경우에 한해 다음처럼 경로를 지정할 수 있습니다.

```text
python scripts/render_and_check.py --ecspresso /absolute/path/to/ecspresso
```

렌더링 실행기는 사용자의 AWS 자격 증명·프로파일·웹 ID·컨테이너 자격 증명 주소·ecspresso 환경변수 설정을 자식 프로세스에 넘기지 않습니다. 임시 홈과 비어 있는 AWS 설정 파일을 사용하며 메타데이터 접근을 끕니다. 이 실습은 `render taskdef`와 `render servicedef`만 호출합니다. `deploy`, `verify`, `diff`, `run`이나 AWS 조회 플러그인은 검증 경로에 포함하지 않습니다.

## 설계 판단

| 결정 | 이유와 제약 |
|---|---|
| 기본 태스크 수 0 | 배포 설정을 검토하되 실행 요청을 하지 않음. 이 값만으로 AWS 작업 자체를 차단하는 것은 아님 |
| `.invalid` 이미지와 0으로 채운 식별자 | 실환경 값을 실수로 끼워 넣지 않도록 정책 검사에서 예시 값만 허용 |
| 256 CPU / 512 MiB | AWS가 지원하는 작은 Linux Fargate 조합. 실제 앱의 부하·메모리 적합성을 검증한 값은 아님 |
| 프라이빗 서브넷 / public IP 끔 | 태스크 직접 공개를 피하는 설계. ECR·Logs 등의 접근 경로는 기반 인프라 책임 |
| non-root / 읽기 전용 rootfs / capability 제거 | 이미지의 실행 권한 축소. 쓰기 공간은 임시 `/tmp` 볼륨으로 한정 |
| 롤링 배포 + circuit breaker | 태스크·ALB 상태 실패 시 롤백하는 구성을 표현. 실제 배포 동작은 시험하지 않음 |
| non-blocking 로그 / 1 MiB 버퍼 | 로그 전송 지연이 앱을 막지 않도록 선택. 버퍼가 차면 로그를 잃을 수 있으며 처리량 검증 필요 |
| ALB 상태 검사 계약 | 이미지에 curl·wget이 있다고 가정하지 않음. `/healthz`의 200 응답은 향후 앱·대상 그룹의 계약 |

AWS의 [Fargate 요구사항](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-tasks-services.html)과 [로그 설정](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_LogConfiguration.html)을 기준으로 구성했습니다. ecspresso 명령 및 파일 형식은 [공식 v3.0.0 문서](https://github.com/kayac/ecspresso/tree/v3.0.0)를 참고합니다.

## Terraform과 ecspresso의 책임

이 저장소는 앱 배포 정의를 다룹니다. VPC나 IAM을 ecspresso가 만든다는 의미로 사용하지 않습니다.

| 기반 인프라 도구(Terraform/CDK 등) | 이 ecspresso 실습 |
|---|---|
| VPC, 서브넷, 라우팅, 엔드포인트 | 주어진 서브넷·보안 그룹 참조 |
| ECS 클러스터, ECR, ALB와 대상 그룹 | 태스크 정의, 서비스 배포 설정 |
| IAM 역할·권한, 로그 그룹·보존 | 역할 ARN 및 로그 그룹 참조 |
| TLS, DNS, 인증, 상태 저장, 비용 통제 | 이미지 다이제스트, 포트, 실행 권한, 롤백 정책 |

실제 환경에서는 같은 ECS 서비스 속성을 두 도구가 동시에 관리하지 않도록 소유권을 결정해야 합니다. 여기서는 기반 인프라를 구현하거나 Terraform 상태를 읽지 않습니다. 관련 개인 IAM 실습은 [terraform-aws-iam-module](https://github.com/justkimama/terraform-aws-iam-module)에서 별도로 다룹니다.

## 구성과 검증

```text
ecs/                     예시 입력과 태스크·서비스 Jsonnet
scripts/                 공식 도구 설치, 렌더링, 정책 검사
tests/                   정상 계약 및 위험한 변경 거부 테스트
docs/                    기반 인프라 계약, ADR, 도구 출처
.github/workflows/       AWS 연결 없는 렌더링 CI
```

CI는 읽기 권한으로 체크아웃하고 버전을 고정한 도구를 설치한 뒤, 렌더링과 같은 24개 테스트를 실행합니다. AWS 자격 증명, OIDC, 배포 단계, 예약 실행은 없습니다. 테스트는 태스크 수 증가, public IP, 실제 계정·이미지, root 실행, 비밀 입력, 넓어진 권한과 로그 목적지 변경 등을 거부합니다.

로컬에서 Windows amd64 / Python 3.12 / ecspresso 3.0.0으로 두 정의의 렌더링과 **24개 테스트 통과**를 확인했습니다. GitHub Actions의 Linux 실행 결과는 각 커밋의 워크플로 기록에서 확인합니다.

## 범위와 후속 실습

이 결과는 Jsonnet 평가와 ECS 정의의 구조·정책 검사를 입증합니다. AWS API의 수락 여부, 이미지 실행, 실제 네트워크 경로, IAM 평가, 상태 검사, 배포 성공·롤백·운영 가용성은 검증하지 않았습니다. 예시 이미지는 내려받거나 실행할 수 없습니다. `desiredCount = 0`은 구성값이며 배포 방지 장치는 아닙니다. 검증 스크립트를 우회해 별도 명령을 실행하지 않습니다.

다음 작업은 앱 이미지 계약 테스트, 네트워크/IAM 계약의 정적 검증, 변경 검토 품질 개선처럼 설명 가능한 단위로 진행합니다. 주 1회 의미 있는 변경과 PR 검토, 월 1회 도구·설계 검토를 기본으로 삼습니다. AI 지원 여부와 테스트의 한계를 계속 기록하고, 이 실습을 회사 업무나 실제 운영 경험으로 소개하지 않습니다.

설계 배경은 [ADR](docs/adr/0001-render-only-portfolio.md), 도구 버전·체크섬은 [출처 기록](docs/toolchain-provenance.md)에 정리했습니다.
