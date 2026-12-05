"""skills/<이름>/SKILL.md 로더.

SKILL.md 맨 위 frontmatter(--- 사이의 `key: value`)에 name·description·owner_only를 적는다.
시스템 프롬프트에는 목록(이름·설명)만 넣고, 본문은 모델이 load_skill 도구로 필요할 때 불러온다.
"""
import os
import re

from langchain_core.tools import tool

SKILLS_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "..", "skills"))
_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SKILL_BYTES = 20_000


def _parse(path: str) -> dict | None:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read(MAX_SKILL_BYTES + 1)
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
    if not m:
        return None
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return {
        "name": meta.get("name", ""),
        "description": meta.get("description", ""),
        "owner_only": meta.get("owner_only", "true").lower() != "false",
        "body": m.group(2).strip(),
    }


def discover_skills(is_owner: bool, skills_dir: str = None) -> dict[str, dict]:
    """사용 가능한 스킬을 {이름: 정보}로 돌려준다. 폴더명과 name이 다르거나 형식이 틀리면 건너뛴다."""
    root = skills_dir or SKILLS_DIR
    found = {}
    if not os.path.isdir(root):
        return found
    for entry in sorted(os.listdir(root)):
        path = os.path.join(root, entry, "SKILL.md")
        if not (_NAME.match(entry) and os.path.isfile(path)):
            continue
        skill = _parse(path)
        if not skill or skill["name"] != entry or not skill["description"]:
            continue
        if skill["owner_only"] and not is_owner:
            continue
        found[entry] = skill
    return found


def build_skill_index(skills: dict[str, dict]) -> str:
    if not skills:
        return ""
    lines = [f"- {name}: {s['description']}" for name, s in skills.items()]
    return (
        "## 사용 가능한 스킬\n"
        "요청이 아래 스킬에 해당하면 먼저 load_skill 도구로 지침을 불러와 그대로 따르세요.\n"
        + "\n".join(lines)
    )


def make_skill_tool(skills: dict[str, dict]):
    @tool
    def load_skill(name: str) -> str:
        """스킬 이름으로 해당 스킬의 상세 지침(SKILL.md 본문)을 불러온다."""
        skill = skills.get(name.strip())
        if skill is None:
            return f"없는 스킬입니다: {name}. 사용 가능: {', '.join(skills) or '없음'}"
        return skill["body"]

    return load_skill
