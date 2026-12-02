"""끼끼의 픽 - 동행복권 회차별 당첨번호·당첨금 자동 반영.

2026년 동행복권 lt645 JSON 응답을 사용합니다.
기존 화면/INITIAL_DATA 형식을 유지하고, 당첨금 정보는 INITIAL_PRIZE_DATA에 저장합니다.
"""
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.error
import socket
from pathlib import Path

INDEX = Path("index.html")
BASE = "https://www.dhlottery.co.kr/lt645"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; KkiKkiLottoUpdater/1.1)",
    "Referer": "https://www.dhlottery.co.kr/lt645/result",
    "Accept": "application/json, text/plain, */*",
}


def get_json(url, params=None):
    """동행복권 API를 일시적 통신 장애에 대비해 재시도합니다."""
    if params:
        url += "?" + urllib.parse.urlencode(params)

    last_error = None
    for attempt in range(1, 6):
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read().decode("utf-8")
            payload = json.loads(raw)
            rows = payload.get("data", {}).get("list")
            if not isinstance(rows, list):
                raise RuntimeError("동행복권 응답에 data.list 배열이 없습니다.")
            return rows
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError,
                socket.timeout, ConnectionError) as exc:
            last_error = exc
            if attempt == 5:
                break
            wait_seconds = min(5 * attempt, 25)
            print(f"동행복권 접속 실패 ({attempt}/5): {exc}; {wait_seconds}초 후 재시도합니다.", flush=True)
            time.sleep(wait_seconds)
        except json.JSONDecodeError as exc:
            raise RuntimeError("동행복권 응답을 JSON으로 해석하지 못했습니다.") from exc

    raise RuntimeError(f"동행복권 서버에 5회 접속을 시도했지만 실패했습니다: {last_error}") from last_error


def normalize_row(row, expected_round=None):
    round_no = int(row["ltEpsd"])
    if expected_round is not None and round_no != expected_round:
        raise ValueError(f"회차 불일치: 요청 {expected_round}, 응답 {round_no}")
    numbers = [int(row[f"tm{i}WnNo"]) for i in range(1, 7)]
    bonus = int(row["bnsWnNo"])
    if len(set(numbers + [bonus])) != 7 or any(n < 1 or n > 45 for n in numbers + [bonus]):
        raise ValueError(f"{round_no}회 당첨번호 형식 오류")
    return round_no, sorted(numbers) + [bonus]


def prize_record(row):
    """회차별 등수별 1게임당 금액·당첨 게임 수와 1등 구매방식 집계."""
    result = {}
    for rank in range(1, 6):
        amount = row.get(f"rnk{rank}WnAmt")
        winners = row.get(f"rnk{rank}WnNope")
        total = row.get(f"rnk{rank}SumWnAmt")
        if amount is not None or winners is not None or total is not None:
            result[f"rank{rank}"] = {
                "perGame": int(amount) if amount is not None else None,
                "winners": int(winners) if winners is not None else None,
                "total": int(total) if total is not None else None,
            }
    for key, field in (("auto", "winType1"), ("manual", "winType2"), ("semi", "winType3")):
        if row.get(field) is not None:
            result[key] = int(row[field])
    if row.get("ltRflYmd"):
        result["date"] = str(row["ltRflYmd"])
    if row.get("wholEpsdSumNtslAmt") is not None:
        result["sales"] = int(row["wholEpsdSumNtslAmt"])
    return result


def fetch_latest_row():
    rows = get_json(f"{BASE}/selectPstLt645Info.do")
    if not rows:
        raise RuntimeError("최신 회차 응답이 비어 있습니다.")
    return max(rows, key=lambda row: int(row["ltEpsd"]))


def fetch_rows(start_round, end_round):
    """10회 안팎의 묶음 조회로 필요한 회차들을 가져오고, 누락은 개별 재조회."""
    found = {}
    start = start_round
    while start <= end_round:
        end = min(end_round, start + 9)
        center = (start + end) // 2
        rows = get_json(
            f"{BASE}/selectPstLt645InfoNew.do",
            {"srchDir": "center", "srchLtEpsd": center},
        )
        for row in rows:
            try:
                r, nums = normalize_row(row)
                if start <= r <= end:
                    found[r] = (nums, prize_record(row))
            except (KeyError, TypeError, ValueError):
                continue
        start = end + 1
        time.sleep(0.25)
    missing = [r for r in range(start_round, end_round + 1) if r not in found]
    for r in missing:
        rows = get_json(
            f"{BASE}/selectPstLt645InfoNew.do",
            {"srchDir": "center", "srchLtEpsd": r},
        )
        row = next((x for x in rows if int(x.get("ltEpsd", -1)) == r), None)
        if row is None:
            raise RuntimeError(f"동행복권에서 {r}회 데이터를 찾지 못했습니다.")
        nums = normalize_row(row, r)[1]
        found[r] = (nums, prize_record(row))
        time.sleep(0.25)
    return found


def locate_object(source, name):
    pattern = rf"(const\s+{re.escape(name)}\s*=\s*)\{{(.*?)\}}(\s*;)"
    match = re.search(pattern, source, re.S)
    if not match:
        raise RuntimeError(f"index.html에서 {name} 영역을 찾지 못했습니다.")
    return match


def read_existing_data(source):
    match = locate_object(source, "INITIAL_DATA")
    data = {}
    for round_text, values_text in re.findall(r"(\d+)\s*:\s*\[([0-9,\s]+)\]", match.group(2)):
        values = [int(value.strip()) for value in values_text.split(",") if value.strip()]
        if len(values) == 7 and len(set(values)) == 7 and all(1 <= n <= 45 for n in values):
            data[int(round_text)] = sorted(values[:6]) + [values[6]]
    if not data:
        raise RuntimeError("기존 회차 데이터가 비어 있거나 형식이 올바르지 않습니다.")
    return match, data


def read_existing_prizes(source):
    try:
        match = locate_object(source, "INITIAL_PRIZE_DATA")
    except RuntimeError:
        return None, {}
    try:
        value = json.loads("{" + match.group(2) + "}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("INITIAL_PRIZE_DATA 형식이 올바르지 않습니다.") from exc
    return match, {int(k): v for k, v in value.items()}


def js_object(data):
    return json.dumps({str(k): data[k] for k in sorted(data)}, ensure_ascii=False, separators=(",", ":"))


def js_number_object(data):
    return "{" + ",".join(f"{k}:[{','.join(map(str, data[k]))}]" for k in sorted(data)) + "}"


def main():
    if not INDEX.exists():
        raise FileNotFoundError("index.html 파일을 찾을 수 없습니다.")
    source = INDEX.read_text(encoding="utf-8")
    data_match, old_data = read_existing_data(source)
    prize_match, old_prizes = read_existing_prizes(source)
    old_latest = max(old_data)
    latest_row = fetch_latest_row()
    api_latest, latest_numbers = normalize_row(latest_row)
    print(f"앱 데이터 최신 회차: {old_latest}회 / 동행복권 최신 회차: {api_latest}회")
    if api_latest < old_latest:
        raise RuntimeError("동행복권 최신 회차가 앱보다 과거입니다. 기존 데이터를 변경하지 않습니다.")

    # 최초 1회는 앱에 들어 있는 전체 회차의 당첨금 자료를 채우고, 이후에는 빠진 회차만 조회합니다.
    prize_start = min(old_data)
    prize_missing = [r for r in range(prize_start, api_latest + 1) if not all(f"rank{k}" in old_prizes.get(r, {}) for k in range(1, 6))]
    number_start = old_latest + 1
    if number_start <= api_latest:
        number_missing = list(range(number_start, api_latest + 1))
    else:
        number_missing = []

    needed = sorted(set(prize_missing + number_missing))
    fetched = fetch_rows(needed[0], needed[-1]) if needed else {}
    for r in number_missing:
        old_data[r] = fetched[r][0]
    # 최신 결과는 별도 최신 API 응답으로 다시 확인해 신뢰성을 높입니다.
    if api_latest not in old_data or old_data[api_latest] != latest_numbers:
        old_data[api_latest] = latest_numbers
    for r in prize_missing:
        record = fetched.get(r, (None, {}))[1]
        if record:
            old_prizes[r] = record

    new_data = js_number_object(old_data)
    source = source[:data_match.start()] + data_match.group(1) + new_data + data_match.group(3) + source[data_match.end():]
    prize_match, _ = read_existing_prizes(source)
    new_prizes = js_object(old_prizes)
    if prize_match:
        source = source[:prize_match.start()] + prize_match.group(1) + new_prizes + prize_match.group(3) + source[prize_match.end():]
    else:
        # 구버전 앱 파일에 데이터 상수를 추가하는 경우에도 화면 구조는 변경하지 않습니다.
        marker = "const REGIONS={"
        if marker not in source:
            raise RuntimeError("INITIAL_PRIZE_DATA 삽입 위치를 찾지 못했습니다.")
        source = source.replace(marker, "const INITIAL_PRIZE_DATA=" + new_prizes + ";\n" + marker, 1)
    INDEX.write_text(source, encoding="utf-8")
    print(f"당첨번호 최신: {api_latest}회 / 당첨금 자료: {len(old_prizes)}회 / 새로 보강: {len(prize_missing)}회")


if __name__ == "__main__":
    main()
