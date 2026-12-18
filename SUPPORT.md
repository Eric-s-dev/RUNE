[简体中文](#zh) · [English](#en) · [한국어](#ko)

<a name="zh"></a>
# RUNE 使用帮助

先读[快速开始](docs/guide.md#guided)和[故障排查](docs/guide.md#troubleshooting)。在项目根目录用以下命令启动空白演示并复现问题。

```sh
python3 -I -S -B run.py --version
python3 -I -S -B verify.py --json
python3 -I -S -B run.py demo --guided
```

用 `Ctrl+C` 结束演示。普通问题、缺陷或想法，请先[搜索议题](https://github.com/Eric-s-dev/RUNE/issues)，再[新建议题](https://github.com/Eric-s-dev/RUNE/issues/new/choose)。可用中、英、韩文。请附 RUNE、系统和 Python 版本，界面或命令、预期和实际结果，以及最小合成样本。

公开议题中禁止粘贴客户材料、完整日志、路径、会话地址、数据库或凭据。涉及泄漏、越权、异常联网的报告请走[私密渠道](SECURITY.md#zh)。无法提供平台授权、账号解封或代发消息。

<a name="en"></a>
# Getting help with RUNE

Start with the [guided demo](docs/guide.en.md#guided) and [troubleshooting](docs/guide.en.md#troubleshooting). Run these commands at the project root to reproduce an issue in a fresh demo.

```sh
python3 -I -S -B run.py --version
python3 -I -S -B verify.py --json
python3 -I -S -B run.py demo --guided
```

Stop with `Ctrl+C`. For questions, bugs or ideas, [search existing issues](https://github.com/Eric-s-dev/RUNE/issues) before [opening one](https://github.com/Eric-s-dev/RUNE/issues/new/choose). Chinese, English and Korean are welcome. Include RUNE, OS and Python versions, the affected screen or command, expected and observed results and a minimal synthetic input.

Keep customer material, raw logs, paths, session URLs, databases and credentials out of public issues. Use [private reporting](SECURITY.md#en) for leaks, unauthorized access or unexpected traffic. We cannot grant platform access, recover accounts or send outreach.

<a name="ko"></a>
# RUNE 사용 도움말

[단계별 데모](docs/guide.ko.md#guided)와 [문제 해결](docs/guide.ko.md#troubleshooting)을 먼저 확인합니다. 프로젝트 루트에서 다음 명령으로 새 데모를 실행해 문제를 재현하세요.

```sh
python3 -I -S -B run.py --version
python3 -I -S -B verify.py --json
python3 -I -S -B run.py demo --guided
```

`Ctrl+C`로 데모를 중단합니다. 일반 질문, 오류 또는 아이디어는 [기존 이슈를 검색](https://github.com/Eric-s-dev/RUNE/issues)한 후 [새 이슈](https://github.com/Eric-s-dev/RUNE/issues/new/choose)를 작성하세요. 중국어, 영어, 한국어가 가능합니다. RUNE, OS, Python 버전, 화면 또는 명령, 예상 및 실제 결과와 최소한의 가상 예시를 적습니다.

고객 자료, 전체 로그, 경로, 세션 URL, 데이터베이스와 인증 정보는 공개하지 마세요. 유출, 무단 접근, 예상하지 못한 통신은 [비공개로 신고](SECURITY.md#ko)하세요. 플랫폼 권한 발급, 계정 복구나 메시지 발송은 제공하지 않습니다.
