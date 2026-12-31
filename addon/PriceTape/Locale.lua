local _, ns = ...

-- 화면에는 숫자와 그림만 두고, 설명은 마우스를 올렸을 때 나오는 말풍선에 넣는다
local ko = {
	PICK = "아이템을 고르세요", D1 = "1일", D7 = "7일", D30 = "30일",
	NO_HISTORY = "기록 없음", NO_HOURLY = "하루 봉만 있음", MIXED = "옵션 섞임 · 최저가", FEW = "매물 적음", UPDATE = "애드온 업데이트 필요",
	SOURCE = "자료: Blizzard", AGO_M = "%d분", AGO_H = "%d시간", AGO = "%s 전 자료",
	MIN = "최저", P10 = "실질 최저", P50 = "중앙", P90 = "90%", MAX = "최고", QTY = "매물", LISTINGS = "%d건",
	OPEN = "시가", HIGH = "고가", LOW = "저가", CLOSE = "종가", SEEN = "빠짐", AVERAGE = "평균",
	HERO = "실질 최저가", HERO_TIP = "싼 쪽부터 전체 수량의 10% 지점. 옆은 하루 전과 비교",
	WAIT = "조회 대기 중", LOADING = "불러오는 중", EMPTY = "매물 없음", PARTIAL = "목록이 일부만 옴", LIVE = "5초마다 갱신 중",
	PAUSED = "거래 중이라 잠시 멈춤", GEAR = "장비는 목록을 새로 고칠 때 갱신", SECRET = "게임이 값을 숨김", ERROR = "조회 오류",
	FLOW = "최근 10분 흐름", DOWN = "빠짐", UP = "올라옴", CANCELS = "더 싼 매물이 남아 있는데 사라진 것은 취소라서 세지 않음. 가장 싼 쪽에서 취소된 것은 구분할 수 없어 섞임", UPTO = "%s 이하만",
	TOTAL = "여기까지 누적", OWN = "내 것", CLICK = "클릭하면 내 가격으로", CLEAR = "오른쪽 클릭하면 지움",
	MINE = "내 가격", MINE_TIP = "팔 가격을 넣고 Enter. 비우면 내 매물 중 가장 싼 값",
	QUEUE = "내 앞 물량", PER_MIN = "%.0f/분", MEASURING = "재는 중", LOSING = "밀림", LOSING_TIP = "빠지는 것보다 새로 끼어드는 게 많거나 같음",
	ETA_TIP = "지금 속도가 이어질 때의 예상", MINUTES = "%d분", HOURS = "%.1f시간",
	BUY = "이 가격 아래로 사면 이득", SELL_AT = "팔 가격", CUT = "수수료 5%", DEPOSIT = "보증금", NO_VENDOR = "상점가를 아직 못 읽음",
	DURATION = "%dh", DURATION_TIP = "보증금 기간. 클릭하면 2 → 8 → 24시간",
	PER_DAY = "하루", SALES = "하루 평균 판매량", SALES_TIP = "최근 %d일 평균. TSM이 추정한 한국 지역 값이라 내 경매장에서 팔리는 양과 다를 수 있음",
	DATE = "%m/%d %H시", HOUR = "%H시", DAY = "%m/%d", FOLD = "접기", CLOSE_TIP = "닫기 (/pt 로 다시 열기)",
}

local en = {
	PICK = "Select an item", D1 = "1D", D7 = "7D", D30 = "30D",
	NO_HISTORY = "No history", NO_HOURLY = "Daily candles only", MIXED = "Mixed variants · lowest", FEW = "Few listings", UPDATE = "Addon update required",
	SOURCE = "Data: Blizzard", AGO_M = "%dm", AGO_H = "%dh", AGO = "%s old",
	MIN = "Lowest", P10 = "Effective low", P50 = "Median", P90 = "90%", MAX = "Highest", QTY = "Listed", LISTINGS = "%d listings",
	OPEN = "Open", HIGH = "High", LOW = "Low", CLOSE = "Close", SEEN = "Left", AVERAGE = "average",
	HERO = "Effective low", HERO_TIP = "Price at the cheapest 10% of quantity, compared with a day ago",
	WAIT = "Waiting to query", LOADING = "Loading", EMPTY = "No listings", PARTIAL = "Partial list", LIVE = "Updating every 5 sec",
	PAUSED = "Paused while trading", GEAR = "Gear updates when the list refreshes", SECRET = "Value hidden by the game", ERROR = "Query error",
	FLOW = "Last 10 minutes", DOWN = "Left", UP = "Added", CANCELS = "Listings pulled while cheaper ones remained are not counted. Cancels at the cheapest price cannot be told apart", UPTO = "up to %s",
	TOTAL = "Total up to here", OWN = "Mine", CLICK = "Click to set as my price", CLEAR = "Right-click to clear",
	MINE = "My price", MINE_TIP = "Type a price and press Enter. Empty uses my cheapest listing",
	QUEUE = "Ahead of me", PER_MIN = "%.0f/min", MEASURING = "measuring", LOSING = "behind", LOSING_TIP = "As much or more is being added than leaving",
	ETA_TIP = "Estimate if the current pace holds", MINUTES = "%dm", HOURS = "%.1fh",
	BUY = "Profit if bought below this", SELL_AT = "Sold at", CUT = "5% cut", DEPOSIT = "Deposit", NO_VENDOR = "Vendor price not loaded yet",
	DURATION = "%dh", DURATION_TIP = "Deposit duration. Click for 2 → 8 → 24 hours",
	PER_DAY = "Daily", SALES = "Average sold per day", SALES_TIP = "Average of the last %d days. TSM's regional estimate, so your auction house may differ",
	DATE = "%m/%d %H:00", HOUR = "%H:00", DAY = "%m/%d", FOLD = "Fold", CLOSE_TIP = "Close (/pt to reopen)",
}

ns.L = GetLocale() == "koKR" and ko or en
