# 도구 버전과 출처

확인일: 2026-11-29 (Asia/Seoul)

ecspresso 공식 [v3.0.0 릴리스](https://github.com/kayac/ecspresso/releases/tag/v3.0.0)의 `checksums.txt`와 GitHub 릴리스 자산 API의 SHA256 값이 일치함을 확인했습니다. 로컬에서는 Windows amd64 압축 파일의 SHA256을 대조한 후 실제 바이너리로 렌더링했습니다. Linux amd64 압축 파일의 값도 공식 체크섬 목록과 대조했으며, Linux에서의 실행 검증은 GitHub Actions 결과를 따릅니다.

| 파일 | SHA256 |
|---|---|
| `ecspresso_3.0.0_windows_amd64.tar.gz` | `28bd657f562da91690530628d1c6085c09ee750e321bd7fc31a75b2d02b68fed` |
| `ecspresso_3.0.0_linux_amd64.tar.gz` | `7a66f09f72bbd3cb581763a7b22825438137ad8ee56d596321609ee364dd6b42` |

체크섬은 `toolchain.json`에 저장합니다. 설치기는 전체 압축을 풀지 않고 이름이 정확히 일치하는 실행 파일만 읽어 `.tools/`에 저장합니다. 이 작업에서 릴리스의 Sigstore 서명까지 검증하지는 않았습니다.

| GitHub Action | 고정한 공식 v6 참조의 커밋 |
|---|---|
| `actions/checkout` | `d23441a48e516b6c34aea4fa41551a30e30af803` |
| `actions/setup-python` | `ece7cb06caefa5fff74198d8649806c4678c61a1` |

Python은 CI에서 3.12 계열을 사용합니다. 도구를 갱신할 때는 버전 제약, 체크섬, 실행기, 예시 정의, 거부 테스트와 이 출처 기록을 함께 검토합니다. 월간 검토를 권장하되 예약 작업은 만들지 않았습니다.
