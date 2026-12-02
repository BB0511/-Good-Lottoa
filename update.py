import json
import re
import time
import urllib.request
from pathlib import Path

INDEX = Path("index.html")
API = "https://www.dhlottery.co.kr/common.do?method=getLottoNumber&drwNo={round_no}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GoodLottoUpdater/1.0)"}


def fetch_round(round_no):
    request = urllib.request.Request(API.format(round_no=round_no), headers=HEADERS)
    with urllib.request.urlopen(request, timeout=25) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if payload.get("returnValue") != "success":
        return None

    if int(payload.get("drwNo", -1)) != round_no:
        raise ValueError(f"응답 회차 불일치: 요청 {round_no}, 응답 {payload.get('drwNo')}")

    numbers = [int(payload[f"drwtNo{i}"]) for i in range(1, 7)]
    bonus = int(payload["bnusNo"])
    if len(set(numbers + [bonus])) != 7 or any(n < 1 or n > 45 for n in numbers + [bonus]):
        raise ValueError(f"{round_no}회 당첨번호 형식 오류")

    return sorted(numbers) + [bonus]


def main():
    if not INDEX.exists():
        raise FileNotFoundError("index.html 파일을 찾을 수 없습니다.")

    source = INDEX.read_text(encoding="utf-8")
    match = re.search(r"(const INITIAL_DATA\s*=\s*)\{(.*?)\}(\s*;\s*const ALL=)", source, re.S)
    if not match:
        raise RuntimeError("index.html에서 INITIAL_DATA 영역을 찾지 못했습니다.")

    old_data = {}
    for round_text, values_text in re.findall(r"(\d+)\s*:\s*\[([0-9,\s]+)\]", match.group(2)):
        values = [int(value.strip()) for value in values_text.split(",") if value.strip()]
        if len(values) == 7 and len(set(values)) == 7 and all(1 <= n <= 45 for n in values):
            old_data[int(round_text)] = sorted(values[:6]) + [values[6]]

    if not old_data:
        raise RuntimeError("기존 회차 데이터가 비어 있거나 형식이 올바르지 않습니다.")

    latest = max(old_data)
    added = []
    for round_no in range(latest + 1, latest + 15):
        try:
            result = fetch_round(round_no)
        except Exception as error:
            print(f"{round_no}회 조회 오류: {error}")
            raise
        if result is None:
            print(f"{round_no}회는 아직 발표되지 않았습니다.")
            break
        old_data[round_no] = result
        added.append(round_no)
        print(f"{round_no}회 데이터 추가: {result}")
        time.sleep(0.25)

    if not added:
        print(f"새로운 회차가 없습니다. 현재 최신 회차: {latest}")
        return

    data_text = "{\n" + ",\n".join(
        f"{round_no}:[{','.join(map(str, old_data[round_no]))}]"
        for round_no in sorted(old_data)
    ) + "\n}"

    updated = source[:match.start()] + match.group(1) + data_text + match.group(3) + source[match.end():]
    INDEX.write_text(updated, encoding="utf-8")
    print(f"index.html 업데이트 완료: {len(added)}개 회차 추가, 최신 {max(old_data)}회")


if __name__ == "__main__":
    main()
