# TaeyulBot — 진행상황 (STATUS)

마지막 갱신: 2026-12-05

## 인프라

| 항목 | 값 |
| --- | --- |
| 런타임 | Python 3.10, discord.py |
| LLM | Gemini 기본/폴백(`GEMINI_MODEL`, 기본 `gemini-3.8-flash`) + Groq(`GROQ_MODEL`, 기본 `openai/gpt-oss-120b`) |
| 자동 검증 | PR마다 pytest와 값 비출력 시크릿 스캔 |

## 마지막 작업 (2026-12-05)

- `GEMINI_MODEL`(`gemini-3.8-flash`)·`GROQ_MODEL`(`openai/gpt-oss-120b`) 및 TTS/이미지 모델 ID를 `app/config.py`와 `.env.example`로 외부화
- `README.md`의 LLM/롤플레이 명령어·환경변수·구조 트리를 최신화하고 고정 공인 IP 노출 제거
- 이전 PR #12 — 종료된 Groq Llama 3.3 70B를 GPT-OSS 120B로 교체

## 다음 작업

- [ ] P1 — 이슈 #11: `.github/workflows/**` CODEOWNERS/ruleset 적용, Action SHA 및 Python 의존성 고정

## 알려진 이슈

| 이슈 | 비고 |
| --- | --- |
| PR이 자동 검증 workflow를 함께 변경할 수 있음 | 이슈 #11에서 코드오너 승인 또는 중앙 required workflow 검토 |
