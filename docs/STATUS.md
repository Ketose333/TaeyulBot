# TaeyulBot — 진행상황 (STATUS)

마지막 갱신: 2026-12-06

## 인프라

| 항목 | 값 |
| --- | --- |
| 런타임 | Python 3.10, discord.py |
| LLM | Gemini 기본/폴백(`GEMINI_MODEL`, 기본 `gemini-3.5-flash-lite`) + Groq(`GROQ_MODEL`, 기본 `openai/gpt-oss-120b`) |
| LLM 오케스트레이션 | LangChain, owner-only 파일·기억·알림 도구, `skills/` 스킬 로더 |
| 자동 검증 | PR마다 pytest와 값 비출력 시크릿 스캔 |
| 운영 | Oracle Cloud VM, systemd `taeyulbot`, 배포 브랜치 `main`, 무료 Gemini 프로젝트(`Gemini API Free`) 키 사용 |
| PC 실행기 허브 | VM `127.0.0.1:8765`(SSH `-L` 터널 전용), 서버 `.env` `RUNNER_TOKEN` 설정됨 |

## 마지막 작업 (2026-12-06)

- `/팔레트`·`/수노` 신기능 추가 및 Suno 자산 완전 이관: Pillow 기반 이미지·URL(SSRF 방어)·아바타 대표 색상 팔레트 PNG 및 하트 이모지 버튼 연동(`app/utils/palette_engine.py`, `app/commands/palette.py`), `E:\AGENTS\music\suno`의 10계열 리듬게임 69어절 Canonical Baseline·가드레일(`app/assets/suno/`)·검증·편곡 길이·LLM 생성 명령(`/수노`, `app/utils/suno_engine.py`, `app/commands/suno.py`) 이관 및 기존 `E:\AGENTS\music\suno` 포인터 축소.
- 웹 연동 및 요약 기능 추가: SSRF 방어 기반 웹 검색·URL 읽기 도구(`app/utils/web_tools.py`), 웹/RSS 30분 변경 감시(`/감시`, `app/services/watch_scheduler.py`), 대화·메시지 요약(`/요약`, 우클릭 `요약하기`), 저장 없는 즉석 비밀번호 생성(`/비번생성`).
- 무료 티어 에이전트 안정화 및 관리 명령 추가: 기본 모델 `gemini-3.5-flash-lite` 전환, 모델 서킷 브레이커(3분 쿨다운), RP 판정기 경량화(6초 타임아웃), 컨텍스트 축소(일반 12턴·RP 20턴), 조건부 도구 바인딩, 타임아웃 분리(일반 30초·에이전트 55초), 3단계+OpenAI 호환 무료 폴백 풀(Cerebras·Mistral·OpenRouter·GitHub Models), `/정리`(채널·DM 봇 메시지 정리), 오너 전용 `/상태`, 하드코딩 메시지 모바일 한 줄 기준(26자 폭) 통일.
- 오류 상세 DM 안내(`app/utils/error_dm.py`) 추가: 오너에게는 시크릿 마스킹된 상세 원인, 비오너에게는 안전 분류 요약만 DM 전송(DM 비허용 시 무시). `/모델선정` 폴백 부연 문구 등 봇 응답 문구 간소화.
- Google AI Studio 프로젝트·키 대칭 정리(`Gemini API Free` / `Gemini Free Key`, `Gemini API Paid` / `Gemini Paid Key`) 및 로컬·운영 VM을 무료 키로 전환.
- `README.md`를 `CAREER` 표준 골격(`docs/readme_standard.md`)에 맞춰 개편.

### 이전 작업 (2026-12-05)

- PR #18 병합·배포(이슈 #14~#17): VM 저장소를 `main` 추적으로 전환, 의존성 설치·재시작, 허브 대기 확인, PC 실행기 터널 접속·명령 3개 등록 확인. 리뷰 — 코드 P1 0·P2 9 수정, 보안 P1 0·P2 6(코드 5·문서 1)

- 이슈 #16: PC 로컬 실행기(`runner/pc_runner.py`)·127.0.0.1 전용 허브(`app/services/runner_hub.py`)·오너 승인 버튼, 허용 목록 명령만 셸 없이 실행
- 이슈 #14·#15·#17: 오너 장기 기억 도구(`data/memory/MEMORY.md`), 예약·반복 알림 스케줄러(`data/reminders.json`), `skills/<이름>/SKILL.md` 로더와 기본 스킬 2개 추가, 오너 도구 호출 한도 8회
- PR #13: langchain·Pillow 버전 고정, `ENABLE_IMAGE_GENERATION` 환경변수화, 기본 브랜치 `main` 전환

- `GEMINI_MODEL`(`gemini-3.8-flash`)·`GROQ_MODEL`(`openai/gpt-oss-120b`) 및 TTS/이미지 모델 ID를 `app/config.py`와 `.env.example`로 외부화
- `README.md`의 LLM/롤플레이 명령어·환경변수·구조 트리를 최신화하고 고정 공인 IP 노출 제거
- 이전 PR #12 — 종료된 Groq Llama 3.3 70B를 GPT-OSS 120B로 교체

## 다음 작업

- [ ] P0 — Discord에서 실제 확인: 기억(`remember`)·알림 등록/발송·`load_skill`·PC 명령 승인 버튼(승인/거절/2분 시간 초과)
- [ ] P2 — 리뷰 잔존 P3: 장기 장애 시 알림 재시도 로그 과다, 실행기 출력 메모리 버퍼링, 부수효과 폴백 차단 시 해당 턴 기록 미저장
- [ ] P1 — 이슈 #11: `.github/workflows/**` CODEOWNERS/ruleset 적용, Action SHA 및 Python 의존성 고정

## 알려진 이슈

| 이슈 | 비고 |
| --- | --- |
| PR이 자동 검증 workflow를 함께 변경할 수 있음 | 이슈 #11에서 코드오너 승인 또는 중앙 required workflow 검토 |
| 직접 의존성은 고정, 하위 의존성은 미고정 | 이슈 #11에서 lock/constraints 도입 검토 |
| README 상단 Discord 실행 화면 스크린샷 미첨부 | 실제 Discord 채팅 화면 캡처 후 추가 예정 (`readme_standard.md`) |
