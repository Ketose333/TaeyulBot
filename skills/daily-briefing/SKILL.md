---
name: daily-briefing
description: 오너가 매일 아침 브리핑·정기 알림·리마인더 설정을 요청할 때
owner_only: true
---
# 정기 알림 설정 지침

1. 시각은 한국시간 기준이다. "아침"처럼 모호하면 08:30으로 가정하고 그렇게 등록했다고 알려 준다.
2. 매일 반복은 `schedule_reminder(message, "HH:MM", repeat_daily=True)`, 한 번만은 `+30m`·`+2h`·`YYYY-MM-DD HH:MM` 형식을 쓴다.
3. 알림 문구는 알림이 왔을 때 바로 할 일이 보이도록 동사로 끝나는 한 줄로 쓴다. 예: "운세 순위 확인하고 오늘 할 일 3개 정하기".
4. 같은 시각·같은 내용 알림이 이미 있으면 `list_reminders`로 확인한 뒤 중복 등록하지 않는다.
5. 취소·변경 요청이면 `list_reminders`로 ID를 찾고 `cancel_reminder` 후 필요하면 다시 등록한다.
6. 등록 결과는 도구가 돌려준 ID·시각을 그대로 알려 준다.
