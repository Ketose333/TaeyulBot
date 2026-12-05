<a id="readme-top"></a>

# 한태율 🔮

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![discord.py](https://img.shields.io/badge/discord.py-5865F2?style=flat-square&logo=discord&logoColor=white)
![matplotlib](https://img.shields.io/badge/matplotlib-11557C?style=flat-square&logo=python&logoColor=white)

Discord 별자리 운세 봇. 오늘의 12별자리 순위·운세·월간 통계 차트를 제공합니다.

---

<!-- PORTFOLIO:FACTS:START -->
- 기간: 2026.06.12 ~ 2026.08.06 (8주) (completed)
- 현재 스택: Python, discord.py, LangChain, Gemini(`gemini-3.8-flash`), Groq(`openai/gpt-oss-120b`), systemd
- 현재 설명: 별자리 운세와 LLM 롤플레이 대화를 제공하는 Discord 봇
- 저장소: https://github.com/Ketose333/TaeyulBot
<!-- PORTFOLIO:FACTS:END -->

## 목차

1. [봇 명령어](#봇-명령어)
2. [로컬 개발](#로컬-개발)
3. [서버 배포 (Oracle Cloud Free Tier 기준)](#서버-배포-oracle-cloud-free-tier-기준)
4. [코드 업데이트](#코드-업데이트)
5. [운영 명령어 모음](#운영-명령어-모음)
6. [환경변수 (.env)](#환경변수-env)
7. [Privileged Intent 설정 (필수)](#privileged-intent-설정-필수)
8. [프로젝트 구조](#프로젝트-구조)
9. [로드맵](#로드맵)
10. [라이선스](#라이선스)
11. [연락처](#연락처)

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 봇 명령어

| 명령어 | 설명 |
|---|---|
| `/운세순위` | 오늘의 12별자리 운세 순위 (어제 대비 🔺🔻 변동 표시) |
| `/운세 [별자리]` | 특정 별자리 운세 + 행운의 색·숫자·방향 (미입력 시 등록된 별자리 사용) |
| `/운세통계 [별자리]` | 이달 별자리 순위 통계 + 추이 그래프 (미입력 시 등록된 별자리 사용) |
| `/별자리 [별자리] [생일]` | 별자리 선택 또는 생일 입력으로 자동 등록 (예: `6월 12일`) |
| `/궁합 [상대] [별자리1] [별자리2]` | 두 별자리의 오행 궁합 점수·풀이 |
| `/리더보드` | 이달 평균 순위가 좋은 이용자 랭킹 (서버 멤버 기준, DM은 전체) |
| `/오늘의기운` | 오늘의 천간·오행 기운과 기운 받는/주의할 별자리 안내 |
| `/이모지생성 [텍스트]` | 한글 텍스트를 디스코드 커스텀 이모지 스타일 PNG로 렌더링 |
| `/하트생성 [색상]` | 지정한 hex 색상의 하트 이모지 PNG 렌더링 |
| `/자유대화 [설정]` | 서버 채널에서 멘션 없이 모든 메시지에 응답하도록 토글 |
| `/대화초기화` | 현재 채널 또는 DM의 AI 대화 기억 초기화 |
| `/생각수준 [수준]` | AI 답변 창의성(temperature: 논리적·일반적·창의적) 설정 |
| `/모델선정 [모델]` | 채널별 주력 AI 모델 선택. 선택지에는 Gemini 10종·Groq 3종의 모델명만 표시 |
| `/롤플레이 시작·끝·이름·사용자명` | 채널/스레드/DM 롤플레이 모드 제어 및 호칭 설정 |

상태를 바꾸는 도구를 호출하기 전에 모델이 실패하면 다른 공급자의 기본 모델로 전환합니다.
도구 호출 이후에 모델이 답변을 완성하지 못하면 재실행 없이 도구가 반환한 결과를 안내합니다.
PC 명령 출력은 이때 종료 코드만 표시합니다.

운세 메시지 내 드랍다운·버튼으로 다른 별자리 전환, 통계 그래프, 프로필(최근 7일 순위 타임라인) 확인 가능.  
미등록 상대에게 궁합을 요청하면 상대가 별자리 선택 또는 생일 입력 후 같은 메시지에서 결과를 확인할 수 있습니다.
User-Installable App — 서버 없이 DM에서도 사용 가능.

### 오너 전용 에이전트 기능 (`OWNER_DISCORD_ID` 대화에서만)

명령어 없이 대화로 요청하면 봇이 도구를 골라 실행합니다.

| 기능 | 예시 요청 | 저장 위치 (Git 제외) |
|---|---|---|
| 장기 기억 (`remember`·`forget_memory`) | "앞으로 완료 보고는 3줄로 해줘, 기억해" (명시적으로 요청하면 내용과 무관하게 기록) | `data/memory/MEMORY.md` |
| 예약·반복 알림 (`schedule_reminder`·`list_reminders`·`cancel_reminder`) | "30분 뒤에 물 마시라고 알려줘", "매일 08:30에 브리핑 알림", "1분 뒤 #잡담에 안녕이라고 말해" | `data/reminders.json` (30초마다 확인, 한국시간, 1분 단위, 다른 채널은 이름·멘션·ID로 지정 — 봇이 들어가 있고 메시지 권한이 있는 모든 서버 채널이 대상, 이름은 요청한 서버를 먼저 찾음) |
| 스킬 (`load_skill`) | `skills/<이름>/SKILL.md` 지침을 필요할 때 불러와 따름 | `skills/` (Git 추적) |
| 작업 파일 (`read_file`·`write_file`·`edit_file`) | "workspace에 메모 파일 만들어줘" | `data/workspace/` |
| PC 명령 (`run_pc_command`) | "CAREER 상태 확인해줘" | PC의 `runner/commands.json` 허용 목록 |

- 오너 세션은 한 응답에서 도구를 최대 8번까지 이어 호출합니다(다른 사용자는 4번, 미디어 도구만).
- `app/persona/MEMORY.md`는 사람이 고치는 원문이고, 봇이 남기는 기억은 런타임 파일에 따로 쌓여 `git pull` 배포와 충돌하지 않습니다.
- 스킬 추가: `skills/<소문자-kebab>/SKILL.md`를 만들고 frontmatter에 `name`(폴더명과 동일)·`description`·`owner_only`(기본 `true`)를 적습니다.

#### PC 로컬 실행기 (`runner/pc_runner.py`)

봇은 VM에서 24시간 돌고, PC 작업만 PC의 실행기가 맡습니다. PC가 꺼져 있으면 PC 명령 도구만 사라집니다.

```
PC 실행기 ──ws──▶ ssh -L 터널 ──▶ VM 127.0.0.1:8765 (봇 허브)
```

1. 서버 `.env`에 `RUNNER_TOKEN`(32자 이상 무작위 값)을 넣고 봇을 재시작합니다. 허브는 `127.0.0.1`에만 열려 공용 포트를 열지 않습니다.
2. PC에서 `runner/commands.example.json`을 `runner/commands.json`으로 복사해 실행할 명령만 남깁니다(Git 제외).
3. PC에서 터널과 실행기를 띄웁니다.
   ```powershell
   ssh -N -L 8765:127.0.0.1:8765 taeyulbot
   $env:RUNNER_TOKEN = "<서버와 같은 값>"; python runner/pc_runner.py
   ```

보안 원칙
- 서버는 **명령 이름과 검증된 인자 1개만** 보낼 수 있고, 실제 argv·작업 폴더는 PC의 `commands.json`에만 있습니다. 셸 없이 실행합니다.
- `needs_approval`(기본 `true`) 명령은 Discord에 **오너만 누를 수 있는 승인 버튼**을 띄우고, 2분 안에 승인하지 않으면 취소합니다.
- 출력은 토큰·키·자격 증명 패턴을 가리고 3,500자로 자른 뒤 돌려보냅니다.
- 연결은 SSH 키(1차)와 `RUNNER_TOKEN`(2차)으로 인증합니다.
- `needs_approval: false`는 **읽기 전용이고 민감 정보를 출력하지 않는 명령**에만 씁니다. 같은 채널의 다른 사람 메시지나 도구 출력에 섞인 지시(프롬프트 주입)로도 호출될 수 있기 때문입니다. 승인 창에는 실행을 부른 메시지가 함께 표시됩니다.
- 승인은 서버(VM) 쪽에서만 이뤄집니다. VM이 장악되면 허용 목록 안의 명령은 승인 없이 실행될 수 있으므로, 허용 목록에는 되돌릴 수 없는 작업(삭제·푸시·결제 등)을 넣지 않습니다.
- 기본 인자 패턴은 경로(`/`, `\`, `:`, `..`)를 막습니다. 경로가 필요한 명령은 `arg_pattern`을 좁게 직접 지정합니다.
- 명령당 실행 시간은 최대 180초이고, 시간 초과 시 하위 프로세스까지 종료합니다. 실행 중에는 같은 채널의 다음 대화가 대기합니다.
- 오너 에이전트 도구는 다른 사람이 함께 있는 채널에서도 오너 메시지에 반응합니다. 민감한 작업은 DM에서 요청하는 것을 권장합니다.
- 부수효과가 있는 도구(기억·알림·PC 명령·파일 쓰기)가 실행된 뒤 모델 호출이 실패하면, 중복 실행을 막기 위해 다른 모델로 다시 시도하지 않습니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

---

## 로컬 개발

```bash
git clone https://github.com/Ketose333/TaeyulBot.git
cd TaeyulBot

python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# .env 열어서 DISCORD_TOKEN 입력
```

```bash
python main.py   # 봇 실행
pytest           # 테스트
```

**한국어 차트 폰트** (Ubuntu 서버에서 처음 실행 시 필요):
```bash
sudo apt install -y fonts-nanum
rm -f ~/.cache/matplotlib/fontlist-*.json
```

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 서버 배포 (Oracle Cloud Free Tier 기준)

### A. 서버 만들기 (최초 1회)

> 이미 VM이 있으면 B로 건너뛰기

**1. VCN 생성**

OCI 콘솔 → `Networking → Virtual Cloud Networks → Start VCN Wizard`  
기본값으로 생성. (인스턴스 생성 화면에서 인라인으로 만들면 Public IP 할당이 안 됨 — 반드시 여기서 먼저 생성)

**2. 인터넷 게이트웨이 확인**

`VCN 상세 → Route Tables → Default Route Table` 에  
`0.0.0.0/0 → Internet Gateway` 규칙이 없으면 추가.  
이게 없으면 SSH가 타임아웃됨.

**3. 인스턴스 생성**

`Compute → Instances → Create Instance`

- Shape: `VM.Standard.E2.1.Micro` (Always Free)
  - A1.Flex (ARM)는 용량 부족으로 생성 안 될 수 있으므로 x86 권장
- Image: Ubuntu 22.04
- VCN: 위에서 만든 VCN 선택, Public Subnet
- SSH Key: **Generate a key pair** → 반드시 `.key` 파일 다운로드해 보관

**4. 공개 IP 확인**

인스턴스 상세 페이지 → `Primary VNIC → Public IP`

---

### B. SSH 접속

SSH 키 파일(`.key`)이 있는 PC에서 실행.
서버 IP(`<SERVER_IP>`)와 키 파일 경로(`<KEY_PATH>`)를 본인 VM 환경에 맞게 바꿔 접속합니다.

**Windows PowerShell — SSH 키 권한 설정 (처음 1회)**
```powershell
# <KEY_PATH>를 실제 경로로, <USERNAME>을 Windows 유저명으로 교체
icacls "<KEY_PATH>" /inheritance:r /grant:r "<USERNAME>:R"
```

**접속**
```bash
ssh -i "<KEY_PATH>" ubuntu@<SERVER_IP>
```

> SSH 키 파일은 분실하면 복구 불가. 구글 드라이브 등 안전한 곳에 백업 권장.

---

### C. VM 초기 설정 (서버에서, 최초 1회)

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git fonts-nanum

git clone https://github.com/Ketose333/TaeyulBot.git
cd TaeyulBot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
nano .env     # DISCORD_TOKEN 입력 → Ctrl+X → Y → Enter
```

**systemd 서비스 등록 (24/7 자동 실행 + 크래시 자동 복구)**

```bash
sudo nano /etc/systemd/system/taeyulbot.service
```

아래 내용 붙여넣기:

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
sudo systemctl enable taeyulbot   # 서버 재부팅 시 자동 시작
sudo systemctl start taeyulbot
sudo systemctl status taeyulbot   # active (running) 확인
```

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 코드 업데이트

로컬에서 수정 → push → 서버에서:

```bash
cd ~/TaeyulBot
git pull
source venv/bin/activate
pip install -r requirements.txt   # requirements.txt 변경 시만
sudo systemctl restart taeyulbot
sudo systemctl status taeyulbot
```

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 운영 명령어 모음

```bash
# 봇 상태 확인
sudo systemctl status taeyulbot

# 봇 재시작 / 중지 / 시작
sudo systemctl restart taeyulbot
sudo systemctl stop taeyulbot
sudo systemctl start taeyulbot

# 실시간 로그
sudo journalctl -u taeyulbot -f

# 최근 로그 50줄
sudo journalctl -u taeyulbot -n 50
```

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 환경변수 (.env)

| 변수 | 필수 | 설명 |
|---|---|---|
| `DISCORD_TOKEN` | ✅ | Discord Developer Portal에서 발급 |
| `GUILD_ID` | ❌ | 개발용 서버 ID — 설정 시 슬래시 커맨드 즉시 반영 (미설정 시 글로벌 동기화, 최대 1시간 소요) |
| `GEMINI_API_KEY` | ❌ | Google Gemini API 키 (대화 기본/폴백 및 TTS) |
| `GROQ_API_KEY` | ❌ | Groq API 키 (대화 폴백/선택 엔진) |
| `GEMINI_MODEL` | ❌ | Gemini 채팅 모델 ID (기본값: `gemini-3.8-flash`) |
| `GROQ_MODEL` | ❌ | Groq 채팅 모델 ID (기본값: `openai/gpt-oss-120b`) |
| `GEMINI_TTS_MODEL` | ❌ | Gemini TTS 모델 ID (기본값: `gemini-2.5-flash-preview-tts`) |
| `GEMINI_TTS_VOICE` | ❌ | Gemini TTS 보이스 이름 (기본값: `Fenrir`) |
| `ENABLE_IMAGE_GENERATION` | ❌ | 이미지 생성 도구 노출 여부 (기본값: `false` — 무료 티어 이미지 쿼터가 0이라 꺼 둠) |
| `OWNER_DISCORD_ID` | ❌ | 오너 Discord 사용자 ID (오너 전용 페르소나 컨텍스트·파일 도구 활성화) |
| `LANGCHAIN_API_KEY` | ❌ | LangSmith 추적 활성화 시 설정 |
| `RUNNER_TOKEN` | ❌ | PC 실행기 공유 토큰(32자 이상 무작위 값). 비우거나 32자 미만(예시값 `changeme`)이면 실행기 허브 비활성 |
| `RUNNER_PORT` | ❌ | PC 실행기 허브 포트 (기본값: `8765`, 127.0.0.1 전용) |

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## Privileged Intent 설정 (필수)

`/리더보드`가 서버 멤버를 식별하려면 **Server Members Intent**가 필요합니다.

Developer Portal → 해당 앱 → **Bot** → **Privileged Gateway Intents** →
**Server Members Intent** 토글 ON → 저장.

> 켜지 않으면 봇 기동 시 `PrivilegedIntentsRequired` 오류로 실행되지 않습니다.
> (봇이 100개 미만 서버에 있으면 별도 인증 없이 사용 가능)

---

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 프로젝트 구조

```
TaeyulBot/
├── main.py
├── app/
│   ├── bot.py                   # 봇 초기화, persistent view 및 Cog 등록
│   ├── config.py                # 환경변수 및 LLM 모델 기본값 관리
│   ├── commands/
│   │   ├── horoscope.py         # 운세 슬래시 커맨드 + 버튼/드랍다운
│   │   ├── bot_settings.py      # 자유대화·대화초기화·생각수준·모델선정
│   │   ├── roleplay.py          # 롤플레이 모드 명령어 그룹
│   │   └── emoji.py             # 이모지·하트 PNG 생성 명령어
│   ├── services/
│   │   ├── llm_service.py       # Gemini/Groq 이중화 대화·도구 호출·RP 판정
│   │   ├── chat_orchestrator.py # 메시지 라우팅·멘션/자유대화 제어
│   │   ├── reminder_scheduler.py # 예약·반복 알림 발송 루프
│   │   ├── runner_hub.py        # PC 실행기 웹소켓 허브(127.0.0.1 전용)
│   │   ├── horoscope_service.py # 운세 생성·캐싱
│   │   ├── stats_service.py     # 월간 통계 집계
│   │   └── ranking_service.py   # 일일 순위 생성
│   ├── persona/                 # 페르소나 프롬프트(SOUL/IDENTITY/EMOTION 등)
│   └── utils/                   # 사주 엔진, 차트, Gemini 미디어, 채널·RP 저장소, 기억·알림·스킬 도구
├── skills/                      # 에이전트 스킬 지침(SKILL.md)
├── runner/                      # PC 로컬 실행기(pc_runner.py)와 명령 허용 목록 예시
├── tests/                       # 단위·명령어·LLM·미디어 테스트
├── .env.example
└── requirements.txt
```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 로드맵

- [x] Discord 대화와 채널별 설정
- [x] 별자리 등록·일일 운세·월간 통계
- [x] 사용자 설치 앱과 DM 사용 지원
- [ ] 운영 데이터의 영속 저장소 전환 검토

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 라이선스

별도 오픈소스 라이선스는 지정되어 있지 않습니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 연락처

- GitHub: [Ketose333](https://github.com/Ketose333)
- 문의: 이 저장소의 GitHub Issues

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

