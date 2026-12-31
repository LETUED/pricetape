-- 화면이나 게임 함수에 기대지 않는 계산만 둔다. PC에서 그대로 시험한다.
local _, ns = ...
local Core = {}
ns.Core = Core

Core.VERSION = 2
Core.CUT = 0.05
Core.DEPOSIT = { [2] = 0.05, [8] = 0.20, [24] = 0.60 }
Core.WINDOW = 600          -- "최근 10분"
Core.GAP = 60              -- 두 조회가 이보다 벌어지면 비교하지 않는다
Core.MEASURE = 180         -- 이만큼 지켜보기 전에는 속도를 말하지 않는다

local function unpackSlots(text, first)
	local out, slot, before = {}, first, ""
	for cell in (text .. ";"):gmatch("([^;]*);") do
		if cell == "=" then cell = before end      -- 앞 칸과 같은 값
		before = cell
		if cell ~= "" then
			local row = {}
			for v in cell:gmatch("[^,]+") do row[#row + 1] = tonumber(v, 36) end
			out[slot] = row
		end
		slot = slot + 1
	end
	return out
end

-- hours[시] = {최저, 10%, 중앙, 90%, 최고, 수량, 건수}, days[날짜] = {시가, 고가, 저가, 종가, 평균수량}. 0은 값 없음
-- sold[날짜] = {하루 판매량 x 100}. 0은 팔린 기록 없음
function Core.decode(data, id)
	local text = data and data.items and data.items[tostring(id)]
	if not text then return end
	local mark, hours, days, sold = text:match("^(%*?)([^|]*)|([^|]*)|(.*)$")
	if not mark then return end
	return {
		mixed = mark == "*",
		hours = hours ~= "" and unpackSlots(hours, data.base) or nil,
		days = unpackSlots(days, data.day),
		sold = sold ~= "" and unpackSlots(sold, data.soldday) or nil,
	}
end

-- 하루 평균, 자료가 있는 날 수, 가장 많은 날
function Core.sales(sold)
	local sum, n, most = 0, 0, 0
	for _, r in pairs(sold or {}) do sum, n, most = sum + r[1], n + 1, math.max(most, r[1]) end
	if n > 0 then return sum / n / 100, n, most / 100 end
end

-- 옵션이 섞인 장비는 10% 값이 0이라 최저가를 대신 쓴다
function Core.main(row) return row[2] > 0 and row[2] or row[1] end

function Core.stats(book)
	local prices, total = {}, 0
	for p, q in pairs(book) do
		prices[#prices + 1] = p
		total = total + q
	end
	if total == 0 then return end
	table.sort(prices)
	local marks, seen, share = {}, 0, { 1, 5, 9 }
	for _, p in ipairs(prices) do
		seen = seen + book[p]
		while #marks < 3 and seen * 10 >= share[#marks + 1] * total do marks[#marks + 1] = p end
	end
	return { prices[1], marks[1], marks[2], marks[3], prices[#prices], total }, prices
end

-- 재료류는 싼 것부터 팔린다. 더 싼 남의 매물이 두 목록에 모두 남아 있는데 사라졌으면 팔린 게 아니라 취소나 만료다.
-- 사는 사람이 자기 매물은 건너뛰므로, 내 매물만 싸게 남은 경우는 판단하지 않는다
local function cheapestLeft(a, b)
	local floor = math.huge
	if a.gear or b.gear then return floor end      -- 장비는 비싼 것도 골라 살 수 있다
	for p, q in pairs(a.book) do
		if p < floor and q > (a.own[p] or 0) and (b.book[p] or 0) > (b.own[p] or 0) then floor = p end
	end
	return floor
end

-- 바뀐 {가격, 증감}. 취소나 만료가 확실한 것은 뺀다. 일부만 도착한 목록이면 두 목록이 모두 확실히 담은 가격까지만 비교한다. 끝 가격은 잘렸을 수 있어 뺀다
function Core.compare(a, b)
	local cap, floor = math.huge, cheapestLeft(a, b)
	if not a.full then cap = math.min(cap, a.top) end
	if not b.full then cap = math.min(cap, b.top) end
	local out = {}
	for p, q in pairs(a.book) do
		local d = (b.book[p] or 0) - q
		if p < cap and (d > 0 or d < 0 and p <= floor) then out[#out + 1] = { p, d } end
	end
	for p, q in pairs(b.book) do
		if p < cap and not a.book[p] then out[#out + 1] = { p, q } end
	end
	table.sort(out, function(x, y) return x[1] > y[1] end)
	return out
end

local Flow = {}
Flow.__index = Flow

function Core.newFlow() return setmetatable({ events = {} }, Flow) end

-- 새 목록을 받아 바뀐 가격대를 돌려준다. 첫 목록이거나 오래 끊겼으면 nil
function Flow:push(snap)
	local prev = self.prev
	self.prev = snap
	if not prev or snap.at - prev.at > Core.GAP then
		self.events, self.start = {}, snap.at
		return
	end
	local changes = Core.compare(prev, snap)
	for _, c in ipairs(changes) do self.events[#self.events + 1] = { snap.at, c[1], c[2] } end
	while self.events[1] and snap.at - self.events[1][1] > Core.WINDOW do table.remove(self.events, 1) end
	return changes
end

-- 매물이 사라졌거나 못 읽었을 때. 다음 목록과 이어 붙이지 않는다
function Flow:reset() self.prev = nil end

function Flow:window(now, top)
	local down, up, value, levels = 0, 0, 0, {}
	for _, e in ipairs(self.events) do
		if now - e[1] <= Core.WINDOW and (not top or e[2] <= top) then
			local l = levels[e[2]] or { 0, 0 }
			levels[e[2]] = l
			if e[3] < 0 then
				down, value, l[1] = down - e[3], value - e[3] * e[2], l[1] - e[3]
			else
				up, l[2] = up + e[3], l[2] + e[3]
			end
		end
	end
	return { down = down, up = up, average = down > 0 and value / down or nil, levels = levels,
		seconds = self.start and math.min(Core.WINDOW, now - self.start) or 0 }
end

-- 10분을 n칸으로 나눈 빠짐·올라옴. 마지막 칸이 지금
function Flow:buckets(now, n)
	local down, up, most = {}, {}, 0
	for i = 1, n do down[i], up[i] = 0, 0 end
	for _, e in ipairs(self.events) do
		local i = n - math.floor((now - e[1]) / Core.WINDOW * n)
		if i >= 1 and i <= n then
			if e[3] < 0 then down[i] = down[i] - e[3] else up[i] = up[i] + e[3] end
			most = math.max(most, down[i], up[i])
		end
	end
	return down, up, most
end

function Core.queue(snap, flow, price, now)
	local ahead = 0
	for p, q in pairs(snap.book) do
		if p <= price then ahead = ahead + q - (snap.own[p] or 0) end
	end
	local w = flow:window(now, price)
	local out = { ahead = ahead, measuring = w.seconds < Core.MEASURE, down = 0, up = 0 }
	if w.seconds > 0 then out.down, out.up = w.down * 60 / w.seconds, w.up * 60 / w.seconds end
	if not out.measuring and out.down > out.up then out.minutes = ahead / (out.down - out.up) end
	return out
end

function Core.deposit(vendor, hours) return vendor * Core.DEPOSIT[hours] end

-- 한 번 유찰돼 보증금을 잃어도 남는 가격
function Core.maxBuy(sell, vendor, hours)
	return math.floor(sell * (1 - Core.CUT) - Core.deposit(vendor, hours))
end

-- 숫자만 적으면 지금 화면의 단위(div)로 읽는다
function Core.parsePrice(text, div)
	local n, unit = (text or ""):gsub("%s", ""):gsub(",", ""):match("^(%d*%.?%d+)(.*)$")
	n = tonumber(n)
	if not n or n <= 0 then return end
	if unit == "골" or unit == "골드" or unit == "g" then return math.floor(n * 10000 + 0.5) end
	if unit == "" then return math.floor(n * (div or 100) + 0.5) end
	if unit == "실버" or unit == "실" or unit == "s" then return math.floor(n * 100 + 0.5) end
end
