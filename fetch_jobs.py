import json
import os
from pathlib import Path
from urllib.parse import unquote, urlencode
from urllib.request import urlopen


BASE_URL = "https://apis.data.go.kr/1051000/recruitment/list"
TARGET_COUNT = 300
PAGE_SIZE = 1000
SENSITIVE_KEYWORDS = (
    "담당자",
    "전화",
    "전화번호",
    "이메일",
    "연락처",
    "email",
    "phone",
    "tel",
    "contact",
    "charger",
)


def load_env_value(name: str) -> str:
    for line in Path(".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError(f".env에 {name} 값이 없습니다.")


def remove_contact_fields(value):
    if isinstance(value, list):
        return [remove_contact_fields(item) for item in value]
    if isinstance(value, dict):
        return {
            key: remove_contact_fields(item)
            for key, item in value.items()
            if not any(keyword in key.lower() for keyword in SENSITIVE_KEYWORDS)
        }
    return value


def is_target_job(job: dict) -> bool:
    recruitment_type = " ".join(
        str(job.get(key, "")) for key in ("recrutSe", "recrutSeNm")
    )
    employment_type = " ".join(
        str(job.get(key, "")) for key in ("hireTypeLst", "hireTypeNmLst")
    )
    return "신입" in recruitment_type or "청년인턴" in employment_type


def fetch_page(api_key: str, page_no: int) -> dict:
    query = urlencode(
        {
            "serviceKey": api_key,
            "resultType": "json",
            "ongoingYn": "Y",
            "numOfRows": PAGE_SIZE,
            "pageNo": page_no,
        }
    )
    with urlopen(f"{BASE_URL}?{query}", timeout=30) as response:
        return json.load(response)


def main():
    api_key = unquote(load_env_value("RECRUITMENT_API_KEY"))
    jobs = []
    seen = set()
    page_no = 1

    while len(jobs) < TARGET_COUNT:
        payload = fetch_page(api_key, page_no)
        if str(payload.get("resultCode", "200")) not in {"0", "200"}:
            raise RuntimeError(payload.get("resultMsg", "API 요청에 실패했습니다."))

        page_jobs = payload.get("result", [])
        if not page_jobs:
            break

        for job in page_jobs:
            job_id = job.get("recrutPblntSn")
            if job_id in seen or not is_target_job(job):
                continue
            seen.add(job_id)
            jobs.append(remove_contact_fields(job))
            if len(jobs) == TARGET_COUNT:
                break

        total_count = int(payload.get("totalCount", 0) or 0)
        if page_no * PAGE_SIZE >= total_count:
            break
        page_no += 1

    Path("jobs.json").write_text(
        json.dumps(jobs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(len(jobs))


if __name__ == "__main__":
    main()
