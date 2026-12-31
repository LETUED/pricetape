# PriceTape

경매장 옆에서 시세 차트와 실시간 호가를 보는 애드온과, 시세를 매시간 모으는 수집기입니다. 비영리이고 블리자드와 관계없습니다.

## 시세 자료
- 원본: Blizzard Battle.net API. 약 1시간마다 바뀝니다.
- [`data` 릴리스](../../releases/tag/data)에 시간마다 파일 하나씩 올라가고, 30일이 지나면 지웁니다.
- `index.json`: 경매장별로 받을 수 있는 시각 목록
- `kr-110-<시각>.json.gz`: `{"time": 시각, "items": {"아이템 번호": [최저, 10%, 중앙, 90%, 최고, 수량, 건수]}}`. 가격은 개당 코퍼이고 백분위는 수량 가중입니다.

매물이 줄어든 것이 판매인지 취소인지는 이 자료로 구분할 수 없습니다.

## 파일
| 파일 | 역할 |
|---|---|
| `collect.py` | 경매장을 받아 품목별 통계로 줄임 |
| `server.py` | GitHub Actions에서 실행. 릴리스에 올리고 오래된 자료를 지움 |
| `sync.py` | PC에 없는 시간만 내려받음 |
| `backfill.py` | 처음 30일의 빈 기록을 [Forever AH](https://forever-ah.com/api/)에서 받아 내 PC에서만 씀 |
| `sales.py` | 내 PC의 TSM 기록에서 하루 판매량 추정치와 지난 30일 시세를 읽음 |
| `export_addon.py` | 애드온이 읽는 파일로 바꿈 |
| `addon/PriceTape` | 게임 애드온 |

시험: `python test_collect.py`, `test_export.py`, `test_server.py`, `test_backfill.py`, `test_addon.py`(`lupa` 필요)
