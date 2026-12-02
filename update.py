
import json
import re
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

INDEX = Path("index.html")

API = "https://www.dhlottery.co.kr/lt645/selectPstLt645InfoNew.do"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://www.dhlottery.co.kr/lt645/result",
}


def fetch_round(round_no):
    params = urlencode({
        "srchDir": "center",
        "srchLtEpsd": round_no,
    })

    request = urllib.request.Request(
        f"{API}?{params}",
        headers=HEADERS
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        content_type = response.headers.get("Content-Type", "")
        raw = response.read().decode("utf-8")

    if "json" not in content_type.lower():
        raise RuntimeError(
            f"{round_no}회: JSON이 아닌 응답을 받았습니다."
        )

    payload = json.loads(raw)
    items = payload.get("data", {}).get("list", [])

    item = next(
        (x for x in items if int(x["ltEpsd"]) == round_no),
        None
    )

    if item is None:
        return None

    numbers = [
        int(item[f"tm{i}WnNo"])
        for i in range(1, 7)
    ]
    bonus = int(item["bnsWnNo"])

    if len(set(numbers + [bonus])) != 7:
        raise ValueError(f"{round_no}회 번호 중복 오류")

    if any(n < 1 or n > 45 for n in numbers + [bonus]):
        raise ValueError(f"{round_no}회 번호 범위 오류")

    return sorted(numbers) + [bonus]


def main():
    if not INDEX.exists():
        raise FileNotFoundError("index.html 파일이 없습니다.")

    source = INDEX.read_text(encoding="utf-8")

    match = re.search(
        r"(const INITIAL_DATA\s*=\s*)\{(.*?)\}(\s*;\s*const ALL=)",
        source,
        re.S
    )

    if not match:
        raise RuntimeError("INITIAL_DATA 영역을 찾지 못했습니다.")

    old_data = {}

    for round_text, values_text in re.findall(
        r"(\d+)\s*:\s*\[([0-9,\s]+)\]",
        match.group(2)
    ):
        values = [
            int(v.strip())
            for v in values_text.split(",")
            if v.strip()
        ]

        if len(values) == 7 and len(set(values)) == 7:
            old_data[int(round_text)] = sorted(values[:6]) + [values[6]]

    if not old_data:
        raise RuntimeError("기존 회차 데이터가 없습니다.")

    latest = max(old_data)
    added = []

    for round_no in range(latest + 1, latest + 15):
        result = fetch_round(round_no)

        if result is None:
            print(f"{round_no}회는 아직 발표되지 않았습니다.")
            break

        old_data[round_no] = result
        added.append(round_no)

        print(f"{round_no}회 추가 완료: {result}")
        time.sleep(0.7)

    if not added:
        print(f"새로운 회차가 없습니다. 최신 회차: {latest}")
        return

    data_text = "{\n" + ",\n".join(
        f"{n}:[{','.join(map(str, old_data[n]))}]"
        for n in sorted(old_data)
    ) + "\n}"

    updated = (
        source[:match.start()]
        + match.group(1)
        + data_text
        + match.group(3)
        + source[match.end():]
    )

    INDEX.write_text(updated, encoding="utf-8")

    print(
        f"업데이트 완료: {len(added)}개 회차 추가, "
        f"최신 {max(old_data)}회"
    )


if __name__ == "__main__":
    main()
