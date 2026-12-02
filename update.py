"""끼끼의 픽 - 동행복권 최신 당첨번호 자동 반영

동행복권 2026년 개편 API를 사용합니다.
- 최신 회차: /lt645/selectPstLt645Info.do
- 특정 회차: /lt645/selectPstLt645InfoNew.do
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

INDEX = Path("index.html")
BASE = "https://www.dhlottery.co.kr/lt645"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; KkiKkiLottoUpdater/1.0)",
    "Referer": "https://www.dhlottery.co.kr/lt645/result",
    "Accept": "application/json, text/plain, */*",
}


def get_json(url, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        content_type = response.headers.get("Content-Type", "")
        raw = response.read().decode("utf-8")
    if "json" not in content_type.lower():
        raise RuntimeError(f"JSON이 아닌 응답을 받았습니다(Content-Type: {content_type}). 접속 대기/차단 여부를 확인하세요.")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("동행복권 응답을 JSON으로 해석하지 못했습니다.") from exc
    rows = payload.get("data", {}).get("list")
    if not isinstance(rows, list):
        raise RuntimeError("동행복권 응답에 data.list 배열이 없습니다.")
    return rows


def normalize_row(row, expected_round=None):
    round_no = int(row["ltEpsd"])
    if expected_round is not None and round_no != expected_round:
        raise ValueError(f"회차 불일치: 요청 {expected_round}, 응답 {round_no}")
    numbers = [int(row[f"tm{i}WnNo"]) for i in range(1, 7)]
    bonus = int(row["bnsWnNo"])
    if len(set(numbers + [bonus])) != 7 or any(n < 1 or n > 45 for n in numbers + [bonus]):
        raise ValueError(f"{round_no}회 당첨번호 형식 오류: {numbers} + 보너스 {bonus}")
    return round_no, sorted(numbers) + [bonus]


def fetch_latest():
    rows = get_json(f"{BASE}/selectPstLt645Info.do")
    if not rows:
        raise RuntimeError("최신 회차 응답이 비어 있습니다.")
    # 최신 조회 API는 보통 1건을 반환하지만, 정렬 여부에 의존하지 않습니다.
    return max((normalize_row(row) for row in rows), key=lambda item: item[0])


def fetch_round(round_no):
    rows = get_json(
        f"{BASE}/selectPstLt645InfoNew.do",
        {"srchDir": "center", "srchLtEpsd": round_no},
    )
    for row in rows:
        if int(row.get("ltEpsd", -1)) == round_no:
            return normalize_row(row, round_no)[1]
    raise RuntimeError(f"동행복권에서 {round_no}회 데이터를 찾지 못했습니다.")


def read_existing_data(source):
    match = re.search(
        r"(const INITIAL_DATA\s*=\s*)\{(.*?)\}(\s*;\s*const ALL\s*=)",
        source,
        re.S,
    )
    if not match:
        raise RuntimeError("index.html에서 INITIAL_DATA 영역을 찾지 못했습니다.")
    data = {}
    for round_text, values_text in re.findall(r"(\d+)\s*:\s*\[([0-9,\s]+)\]", match.group(2)):
        values = [int(value.strip()) for value in values_text.split(",") if value.strip()]
        if len(values) == 7 and len(set(values)) == 7 and all(1 <= n <= 45 for n in values):
            data[int(round_text)] = sorted(values[:6]) + [values[6]]
    if not data:
        raise RuntimeError("기존 회차 데이터가 비어 있거나 형식이 올바르지 않습니다.")
    return match, data


def main():
    if not INDEX.exists():
        raise FileNotFoundError("index.html 파일을 찾을 수 없습니다.")

    source = INDEX.read_text(encoding="utf-8")
    match, old_data = read_existing_data(source)
    old_latest = max(old_data)
    api_latest, latest_numbers = fetch_latest()
    print(f"앱 데이터 최신 회차: {old_latest}회 / 동행복권 최신 회차: {api_latest}회")

    if api_latest <= old_latest:
        print("새로운 당첨 결과가 아직 없습니다. 기존 데이터를 유지합니다.")
        return

    added = []
    # 최신 회차만 추가하지 않고, 중간 회차가 빠졌을 경우에도 순서대로 복구합니다.
    for round_no in range(old_latest + 1, api_latest + 1):
        numbers = latest_numbers if round_no == api_latest else fetch_round(round_no)
        old_data[round_no] = numbers
        added.append(round_no)
        print(f"{round_no}회 데이터 추가: {numbers}")
        if round_no != api_latest:
            time.sleep(0.7)

    data_text = "{\n" + ",\n".join(
        f"{round_no}:[{','.join(map(str, old_data[round_no]))}]"
        for round_no in sorted(old_data)
    ) + "\n}"
    updated = (
        source[:match.start()]
        + match.group(1)
        + data_text
        + match.group(3)
        + source[match.end():]
    )
    INDEX.write_text(updated, encoding="utf-8")
    print(f"완료: {len(added)}개 회차 추가, 최신 {max(old_data)}회")


if __name__ == "__main__":
    main()
