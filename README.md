<a id="readme-top"></a>

# 한태율

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![discord.py](https://img.shields.io/badge/discord.py-5865F2?style=flat-square&logo=discord&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![matplotlib](https://img.shields.io/badge/matplotlib-11557C?style=flat-square&logo=python&logoColor=white)

별자리 운세, 월간 통계 차트, Gemini·Groq 기반 페르소나 대화와 롤플레이를 제공하는 Discord 봇입니다. 서버 채널과 개인 DM(User-Installable App)에서 모두 동작합니다.

<!-- PORTFOLIO:FACTS:START -->
- 기간: 2026.06.12 ~ 2026.08.06 (8주) (completed)
- 현재 스택: Python, discord.py, LangChain, Gemini(`gemini-3.8-flash`), Groq(`openai/gpt-oss-120b`), systemd
- 현재 설명: 별자리 운세와 LLM 롤플레이 대화를 제공하는 Discord 봇
- 저장소: https://github.com/Ketose333/TaeyulBot
<!-- PORTFOLIO:FACTS:END -->

## 목차

- [프로젝트 소개](#프로젝트-소개)
  - [기술 스택](#기술-스택)
- [시작하기](#시작하기)
  - [사전 요구사항](#사전-요구사항)
  - [설치](#설치)
  - [환경변수 (.env)](#환경변수-env)
  - [Privileged Intent 설정](#privileged-intent-설정)
- [사용법](#사용법)
  - [슬래시 명령어](#슬래시-명령어)
  - [오너 전용 에이전트 기능](#오너-전용-에이전트-기능)
  - [PC 로컬 실행기](#pc-로컬-실행기)
- [서버 배포](#서버-배포)
- [구조](#구조)
- [로드맵](#로드맵)
- [라이선스](#라이선스)
- [연락처](#연락처)

## 프로젝트 소개

매일 바뀌는 12별자리 운세·순위·오행 궁합을 Discord 인터랙션 UI로 제공하고, 같은 봇 안에서 페르소나 대화와 롤플레이, 오너 전용 개인 자동화 도구까지 함께 쓰기 위해 만든 1인 프로젝트입니다.

- **운세·통계**: 일일 12별자리 순위, 어제 대비 순위 변동, 이달 추이 그래프, 서버 리더보드, 오행 궁합과 미등록 상대 초대 흐름을 지원합니다.
- **이중화·다단계 폴백 LLM 대화**: 채널별로 Gemini 10종과 Groq 3종 중 주력 모델을 고를 수 있고, 실패 시 같은 공급자 경량 모델 → 반대 공급자 → 설정된 OpenAI 호환 무료 공급자(Cerebras·Mistral·OpenRouter·GitHub Models) 순으로 전환합니다. 일반 대화는 최근 12턴·30초 타임아웃, 에이전트 도구 요청은 55초 타임아웃과 조건부 도구 바인딩으로 무료 티어 토큰을 절약합니다.
- **오류 DM 안내**: 채널에는 짧은 오류 문구만 남기고, 요청자 DM으로 오류 원인을 전달합니다. 오너(`OWNER_DISCORD_ID`)에게는 시크릿을 마스킹한 상세 원인을, 비오너에게는 안전한 분류 요약만 보내며 DM이 닫혀 있으면 조용히 건너뜁니다.
- **웹 검색 · 링크 요약 · 변경 감시**: 대화 중 웹 검색·URL 읽기를 조건부로 실행(SSRF 차단 적용)하고, 오너 전용 `/감시`로 웹페이지·RSS 변경을 30분마다 점검해 알립니다.
- **대화·메시지 요약**: `/요약`으로 최근 채널 대화를 3~5줄로 정리하며, 봇 미초대 서버에서도 `텍스트` 옵션이나 메시지 우클릭 `요약하기`로 요약할 수 있습니다.
- **롤플레이와 미디어**: `/롤플레이` 전용 스레드 생성·화자 판별, 한글 텍스트·하트 커스텀 이모지 PNG 생성, Gemini TTS를 제공합니다.
- **오너 에이전트**: 장기 기억, 예약·반복 알림, `skills/` 스킬 로더, SSH 터널 기반 PC 로컬 명령 실행(오너 승인 버튼 포함)을 지원합니다.

### 기술 스택

- **언어·봇 프레임워크**: Python 3.10+, discord.py
- **LLM·미디어**: LangChain, Google Gemini(`gemini-3.5-flash-lite`, `gemini-2.5-flash-preview-tts`), Groq(`openai/gpt-oss-120b`), matplotlib, Pillow
- **운영·배포**: Oracle Cloud Free Tier (Ubuntu), systemd, pytest

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 시작하기

### 사전 요구사항

- Python 3.10 이상
- Discord Bot Token (Developer Portal 발급)
- 대화 기능 사용 시 `GEMINI_API_KEY` 또는 `GROQ_API_KEY`
- Linux 서버에서 한글 차트를 그리려면 `fonts-nanum` 패키지 필요

### 설치

```bash
git clone https://github.com/Ketose333/TaeyulBot.git
cd TaeyulBot

python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# .env에 DISCORD_TOKEN 등 필요한 값을 입력
```

로컬 실행과 테스트는 프로젝트 루트에서 바로 돌립니다.

```bash
python main.py
pytest
```

Ubuntu 서버에서 처음 실행할 때는 한글 폰트와 matplotlib 캐시를 한 번 정리합니다.

```bash
sudo apt install -y fonts-nanum
rm -f ~/.cache/matplotlib/fontlist-*.json
```

### 환경변수 (.env)

| 변수 | 필수 | 설명 |
| --- | --- | --- |
| `DISCORD_TOKEN` | 필수 | Discord Developer Portal에서 발급한 봇 토큰 |
| `GUILD_ID` | 선택 | 개발용 서버 ID. 지정하면 슬래시 명령을 해당 서버에 즉시 동기화 (미지정 시 글로벌 동기화) |
| `GEMINI_API_KEY` | 선택 | Google Gemini API 키 (대화 기본/폴백 및 TTS) |
| `GROQ_API_KEY` | 선택 | Groq API 키 (대화 선택/폴백 엔진) |
| `GEMINI_MODEL` | 선택 | Gemini 기본 채팅 모델 ID (기본값: `gemini-3.5-flash-lite`) |
| `GROQ_MODEL` | 선택 | Groq 기본 채팅 모델 ID (기본값: `openai/gpt-oss-120b`) |
| `GEMINI_TTS_MODEL` | 선택 | Gemini TTS 모델 ID (기본값: `gemini-2.5-flash-preview-tts`) |
| `GEMINI_TTS_VOICE` | 선택 | Gemini TTS 보이스 이름 (기본값: `Fenrir`) |
| `ENABLE_IMAGE_GENERATION` | 선택 | 이미지 생성 도구 노출 여부 (기본값: `false`) |
| `OWNER_DISCORD_ID` | 선택 | 오너 Discord 사용자 ID (오너 전용 페르소나·도구·상세 오류 DM 활성화) |
| `LANGCHAIN_API_KEY` | 선택 | LangSmith 추적 활성화 시 설정 |
| `CEREBRAS_API_KEY` / `CEREBRAS_MODEL` | 선택 | Cerebras 무료 폴백 API 키 및 모델 (기본값: `llama-3.3-70b`) |
| `MISTRAL_API_KEY` / `MISTRAL_MODEL` | 선택 | Mistral 무료 폴백 API 키 및 모델 (기본값: `mistral-small-latest`) |
| `OPENROUTER_API_KEY` / `OPENROUTER_MODEL` | 선택 | OpenRouter 무료 폴백 API 키 및 모델 (기본값: `openrouter/free`) |
| `GITHUB_MODELS_TOKEN` / `GITHUB_MODELS_MODEL` | 선택 | GitHub Models 폴백 토큰 및 모델 (기본값: `openai/gpt-4o-mini`) |
| `RUNNER_TOKEN` | 선택 | PC 실행기 공유 토큰 (32자 이상 무작위 값, 미설정 또는 32자 미만이면 허브 비활성) |
| `RUNNER_PORT` | 선택 | PC 실행기 허브 포트 (기본값: `8765`, `127.0.0.1` 전용) |

### Privileged Intent 설정

`/리더보드`에서 서버 멤버를 식별하려면 Discord Developer Portal의 **Bot > Privileged Gateway Intents**에서 **Server Members Intent**와 **Message Content Intent**를 켜야 합니다. 켜지 않으면 기동 시 `PrivilegedIntentsRequired` 오류가 발생합니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 사용법

### 슬래시 명령어

| 명령어 | 설명 | 예시 |
| --- | --- | --- |
| `/운세순위` | 오늘의 12별자리 순위와 전일 대비 변동 표시 | `/운세순위` |
| `/운세 [별자리]` | 특정 별자리 운세와 행운의 색·숫자·방향 조회 (미입력 시 등록 별자리 사용) | `/운세 사자자리` |
| `/운세통계 [별자리]` | 이달 별자리 순위 통계와 추이 그래프 출력 | `/운세통계` |
| `/별자리 [별자리] [생일]` | 별자리 직접 선택 또는 생일 입력으로 등록 | `/별자리 생일:6월 12일` |
| `/궁합 [상대] [별자리1] [별자리2]` | 두 별자리의 오행 궁합 점수와 풀이 조회 | `/궁합 상대:@유저` |
| `/리더보드` | 이달 평균 순위 랭킹 (서버는 멤버 기준, DM은 전체) | `/리더보드` |
| `/오늘의기운` | 오늘의 천간·오행 기운과 기운 받는/주의할 별자리 안내 | `/오늘의기운` |
| `/이모지생성 [텍스트]` | 한글 텍스트를 커스텀 이모지 스타일 PNG로 렌더링 | `/이모지생성 잘살게` |
| `/하트생성 [색상]` | 지정한 hex 색상의 하트 이모지 PNG 렌더링 | `/하트생성 #112233` |
| `/팔레트 [이미지] [유저] [url] [개수]` | 이미지·URL·아바타에서 대표 색상 팔레트 PNG 추출 및 하트 이모지 연동 | `/팔레트 개수:5` |
| `/수노 프리셋·생성·검증·길이` | 10계열 리듬게임 Baseline 프리셋, Suno 프롬프트 생성, 69어절 가드레일 검증, 편곡 길이 계산 | `/수노 프리셋 장르:DnB (174)` |
| `/자유대화 [설정]` | 서버 채널에서 멘션 없이 모든 메시지에 응답하도록 전환 | `/자유대화 True` |
| `/대화초기화` | 현재 채널 또는 DM의 AI 대화 기억 초기화 | `/대화초기화` |
| `/생각수준 [수준]` | AI 답변 온도 설정 (논리적·일반적·창의적) | `/생각수준 논리적` |
| `/모델선정 [모델]` | 채널별 주력 AI 모델 선택 (Gemini 10종·Groq 3종) | `/모델선정 Gemini 3.8 Flash` |
| `/정리 [개수] [기억초기화]` | 이 채널 또는 DM에서 봇이 보낸 메시지를 최근 N개(기본 20, 최대 100) 삭제 | `/정리 개수:30 기억초기화:True` |
| `/요약 [개수] [텍스트]` | 최근 채널 대화나 붙여넣은 텍스트를 3~5줄 핵심 요약 (메시지 우클릭 `요약하기` 지원) | `/요약 개수:30` |
| `/감시 추가·목록·삭제·점검` | 웹페이지·RSS 변경 감시 등록·조회·삭제·즉시 점검 (오너 전용, 30분 주기) | `/감시 추가 이름:공지 url:https://...` |
| `/비번생성 [길이] [특수문자]` | 저장·로깅 없이 암호학적 난수 비밀번호 즉석 생성 (`ephemeral`) | `/비번생성 길이:16 특수문자:없음` |
| `/상태` | 현재 채널 모델·공급자·PC 실행기·최근 모델 실패 상태 조회 (오너 전용) | `/상태` |
| `/롤플레이 시작·끝·이름·사용자명` | 채널·스레드·DM 롤플레이 모드 제어 및 호칭 설정 | `/롤플레이 시작 주제:폐쇄된 연구소` |

운세 메시지 아래 드롭다운과 버튼으로 다른 별자리 전환, 통계 그래프, 최근 7일 순위 프로필을 바로 볼 수 있습니다. 미등록 상대에게 `/궁합`을 요청하면 상대가 버튼으로 별자리나 생일을 등록한 뒤 같은 메시지에 결과가 갱신됩니다.

### 오너 전용 에이전트 기능

`OWNER_DISCORD_ID`와 일치하는 사용자의 대화에서는 자연어 요청으로 아래 도구를 사용할 수 있습니다. 오너 세션은 한 응답에서 도구를 최대 8회까지 이어 호출합니다(일반 사용자는 미디어 도구 최대 4회).

| 기능 | 예시 요청 | 저장 위치 |
| --- | --- | --- |
| 장기 기억 (`remember`, `forget_memory`) | "앞으로 완료 보고는 3줄로 해줘, 기억해" | `data/memory/MEMORY.md` (Git 제외) |
| 예약·반복 알림 (`schedule_reminder`, `list_reminders`, `cancel_reminder`) | "매일 08:30에 브리핑 알림", "1분 뒤 #잡담에 안녕이라고 말해" | `data/reminders.json` (Git 제외, 30초 주기·KST 기준) |
| 스킬 (`load_skill`) | `skills/<이름>/SKILL.md` 지침을 필요할 때 불러와 수행 | `skills/` (Git 추적) |
| 작업 파일 (`read_file`, `write_file`, `edit_file`) | "workspace에 메모 파일 만들어줘" | `data/workspace/` (Git 제외) |
| PC 명령 (`run_pc_command`) | "CAREER 상태 확인해줘" | PC의 `runner/commands.json` 허용 목록 (Git 제외) |

`app/persona/MEMORY.md`는 사람이 관리하는 정적 원문이고, 대화 중 기록되는 런타임 기억은 `data/memory/MEMORY.md`에 분리 저장되어 `git pull` 배포와 충돌하지 않습니다.

### PC 로컬 실행기

봇 본체는 VM에서 24시간 실행하고, 로컬 PC 작업만 `runner/pc_runner.py`가 SSH 포트 포워딩을 통해 처리합니다. PC 실행기가 꺼져 있으면 PC 명령 도구만 비활성화됩니다.

```text
PC 실행기 ──ws──▶ ssh -L 터널 ──▶ VM 127.0.0.1:8765 (봇 허브)
```

1. 서버 `.env`에 32자 이상 무작위 `RUNNER_TOKEN`을 넣고 봇을 재시작합니다. 허브는 `127.0.0.1`에만 바인딩됩니다.
2. PC에서 `runner/commands.example.json`을 `runner/commands.json`으로 복사해 허용할 명령만 남깁니다.
3. PC에서 터널과 실행기를 띄웁니다.

```powershell
ssh -N -L 8765:127.0.0.1:8765 taeyulbot
$env:RUNNER_TOKEN = "<서버와 같은 값>"; python runner/pc_runner.py
```

실행기는 `commands.json`에 등록된 명령만 셸 없이 실행하며, `needs_approval`(기본 `true`) 명령은 Discord에 오너 전용 승인 버튼(2분 제한)을 띄웁니다. 출력은 토큰·키 패턴을 마스킹한 뒤 3,500자로 잘라 반환하고, 부수효과 도구 실행 뒤 모델 응답이 실패하면 중복 실행을 막기 위해 다른 모델로 재시도하지 않습니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 서버 배포

Oracle Cloud Free Tier(`VM.Standard.E2.1.Micro`, Ubuntu 22.04) + systemd 기준 배포 구성입니다.

### 최초 서버 구성

1. OCI 콘솔에서 VCN(Public Subnet, Default Route Table에 `0.0.0.0/0 -> Internet Gateway` 포함)과 인스턴스를 생성하고 SSH 키(`.key`)를 받습니다.
2. 서버에 접속해 Python·폰트를 설치하고 저장소를 클론한 뒤 `.env`를 작성합니다.

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git fonts-nanum

git clone https://github.com/Ketose333/TaeyulBot.git
cd TaeyulBot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

3. `/etc/systemd/system/taeyulbot.service`를 등록하고 시작합니다.

```ini
[Unit]
Description=한태율 Discord Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/TaeyulBot
ExecStart=/home/ubuntu/TaeyulBot/venv/bin/python main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now taeyulbot
sudo systemctl status taeyulbot
```

### 업데이트 및 운영 명령

```bash
# 코드 반영 후 재시작
cd ~/TaeyulBot && git pull && sudo systemctl restart taeyulbot

# 상태·로그 확인
sudo systemctl status taeyulbot
sudo journalctl -u taeyulbot -n 50 --no-pager
sudo journalctl -u taeyulbot -f
```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 구조

```text
TaeyulBot/
├── main.py                      # 엔트리포인트
├── app/
│   ├── bot.py                   # 봇 초기화, persistent view·Cog 등록
│   ├── config.py                # 환경변수 및 모델 카탈로그 관리
│   ├── commands/
│   │   ├── horoscope.py         # 운세·순위·통계·궁합·리더보드·기운 명령
│   │   ├── horoscope_ui.py      # 운세 버튼·드롭다운·모달 인터랙션
│   │   ├── horoscope_embeds.py  # 운세·통계 Embed 빌더
│   │   ├── bot_settings.py      # 자유대화·대화초기화·생각수준·모델선정
│   │   ├── roleplay.py          # 롤플레이 명령 그룹
│   │   ├── emoji.py             # 이모지·하트 PNG 생성 명령
│   │   ├── palette.py           # 이미지·아바타 색상 팔레트 PNG 생성 명령
│   │   └── suno.py              # Suno 프리셋·생성·69어절 검증·편곡 길이 명령 그룹
│   ├── services/
│   │   ├── llm_service.py       # Gemini/Groq 이중화 대화·도구 호출·RP 판정
│   │   ├── chat_orchestrator.py # 메시지 라우팅·응답·오류 DM 처리
│   │   ├── reminder_scheduler.py # 예약·반복 알림 발송 루프
│   │   ├── runner_hub.py        # PC 실행기 웹소켓 허브 (127.0.0.1 전용)
│   │   ├── horoscope_service.py # 일일 운세 생성·캐싱
│   │   ├── stats_service.py     # 월간 통계 집계
│   │   └── ranking_service.py   # 일일 순위 생성
│   ├── persona/                 # 페르소나 프롬프트 (SOUL/IDENTITY/EMOTION 등)
│   └── utils/                   # 사주 엔진, 차트, Gemini 미디어, error_dm, 저장소·도구
├── skills/                      # 에이전트 스킬 지침 (SKILL.md)
├── runner/                      # PC 로컬 실행기 (pc_runner.py)와 허용 목록 예시
├── tests/                       # 단위·명령어·LLM·오류 DM·미디어 테스트
├── docs/STATUS.md               # 운영 상태 및 작업 이력
├── .env.example
└── requirements.txt
```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 로드맵

- [x] Discord 별자리 운세·순위·월간 통계·오행 궁합
- [x] 채널별 모델 선택·공급자 폴백·오류 상세 DM 안내
- [x] User-Installable App 및 DM 사용 지원
- [x] 오너 전용 기억·알림·스킬·PC 로컬 실행기
- [ ] 운영 데이터 영속 저장소 전환 검토
- [ ] Discord 실행 화면 스크린샷 추가

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 라이선스

개인 포트폴리오 저장소이며 별도 오픈소스 라이선스는 지정되어 있지 않습니다.

## 연락처

- GitHub: [Ketose333](https://github.com/Ketose333)
- Email: amumalbot4@gmail.com

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>
