# TaeyulBot — 진행상황 (STATUS)

마지막 갱신: 2026-12-05

## 인프라

| 항목 | 값 |
| --- | --- |
| 런타임 | Python 3.10, discord.py |
| LLM | Gemini 기본/폴백(`GEMINI_MODEL`, 기본 `gemini-3.8-flash`) + Groq(`GROQ_MODEL`, 기본 `openai/gpt-oss-120b`) |
| LLM 오케스트레이션 | LangChain, owner-only 파일·기억·알림 도구, `skills/` 스킬 로더 |
| 자동 검증 | PR마다 pytest와 값 비출력 시크릿 스캔 |

## 마지막 작업 (2026-12-05)

- 이슈 #16: PC 로컬 실행기(`runner/pc_runner.py`)·127.0.0.1 전용 허브(`app/services/runner_hub.py`)·오너 승인 버튼, 허용 목록 명령만 셸 없이 실행
- 이슈 #14·#15·#17: 오너 장기 기억 도구(`data/memory/MEMORY.md`), 예약·반복 알림 스케줄러(`data/reminders.json`), `skills/<이름>/SKILL.md` 로더와 기본 스킬 2개 추가, 오너 도구 호출 한도 8회
- PR #13: langchain·Pillow 버전 고정, `ENABLE_IMAGE_GENERATION` 환경변수화, 기본 브랜치 `main` 전환

- `GEMINI_MODEL`(`gemini-3.8-flash`)·`GROQ_MODEL`(`openai/gpt-oss-120b`) 및 TTS/이미지 모델 ID를 `app/config.py`와 `.env.example`로 외부화
- `README.md`의 LLM/롤플레이 명령어·환경변수·구조 트리를 최신화하고 고정 공인 IP 노출 제거
- 이전 PR #12 — 종료된 Groq Llama 3.3 70B를 GPT-OSS 120B로 교체

## 다음 작업

- [ ] P1 — 이슈 #11: `.github/workflows/**` CODEOWNERS/ruleset 적용, Action SHA 및 Python 의존성 고정

## 알려진 이슈

| 이슈 | 비고 |
| --- | --- |
| PR이 자동 검증 workflow를 함께 변경할 수 있음 | 이슈 #11에서 코드오너 승인 또는 중앙 required workflow 검토 |
| 직접 의존성은 고정, 하위 의존성은 미고정 | 이슈 #11에서 lock/constraints 도입 검토 |
