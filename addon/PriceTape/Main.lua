-- 조회만 한다. 구매·등록·취소 함수는 부르지 않는다.
local _, ns = ...
local Core, L, C = ns.Core, ns.L, ns.C

local POLL = 5             -- 보고 있는 아이템을 다시 조회하는 간격(초)
local YIELD = 3            -- 다른 창이 조회한 직후에는 이만큼 비켜 준다
local SETTLE = 0.7         -- 스캔이 훑는 아이템을 따라가지 않도록 이만큼 멈춰 있어야 바꾼다
local SLOTS = 3
local WIDTH, PAD = 420, 12
local INNER = WIDTH - PAD * 2
local ROWS, ROW_H = 10, 18
local BAR_X, BAR_W = 72, 286     -- 호가 막대가 시작하는 곳과 가장 긴 길이
local COLUMNS = 30               -- 10분을 20초씩
local TUG = INNER - 100
local FLASH = 1.4
local SALE_DAYS, SALE_H = 7, 18
local HEIGHT
local KEEP_DAYS, KEEP_ITEMS = 7, 50

local db, frame, chart, loginAt
local item                 -- { id, key, sorts }
local snap, flow, flash, beat = nil, Core.newFlow(), {}, 0
local ahOpen, slot, slotAt = false, 0, 0
local lastPoll, sentAt, foreignAt, busyUntil, ours = 0, nil, 0, 0, false
local pending, status, scroll = nil, "", 0

ns.dayOffset = 0

local comma = ns.comma

local function secret(v) return issecretvalue and issecretvalue(v) or false end

local function log(text)
	local l = db.log
	l[#l + 1] = date("%m-%d %H:%M:%S ") .. text
	while #l > 200 do table.remove(l, 1) end
end

---------------------------------------------------------------- 시세 자료

-- 칸마다 같은 자료가 들어 있고 PC가 계속 새로 쓴다. 이미 읽은 애드온은 다시 읽을 수 없어 다음 칸을 읽는다
local function loadData()
	if slot >= SLOTS then return end
	slot, slotAt = slot + 1, time()
	local old = PriceTapeData
	local ok, why = C_AddOns.LoadAddOn("PriceTape_Data" .. slot)
	local d = PriceTapeData
	if not ok or not d or d == old then
		log(format("자료 %d번 실패: %s", slot, tostring(why)))
		return
	end
	log(format("자료 %d번: 쓴시각-접속=%d초, 시세 %s", slot, d.written - loginAt, date("%H:%M", d.time)))
	ns.dataNote = d.version ~= Core.VERSION and L.UPDATE or nil
	ns.dayOffset = d.offset or 0
	return true
end

local function history()
	local d = PriceTapeData
	if not (item and d and d.version == Core.VERSION) then return end
	local ok, h = pcall(Core.decode, d, item.id)
	return ok and h or nil
end

---------------------------------------------------------------- 흐름 저장 (1분 단위)

local function record(changes)
	local down, up, value = 0, 0, 0
	for _, c in ipairs(changes) do
		if c[2] < 0 then down, value = down - c[2], value - c[2] * c[1] else up = up + c[2] end
	end
	if down == 0 and up == 0 then return end
	local mine = db.flow[item.id] or {}
	db.flow[item.id] = mine
	local minute = math.floor(time() / 60)
	local m = mine[minute] or { 0, 0, 0 }
	mine[minute] = m
	m[1], m[2], m[3] = m[1] + down, m[2] + up, m[3] + value
end

local function seenInHour(hour)
	local mine = item and db.flow[item.id]
	if not mine then return end
	local down, value = 0, 0
	for minute = hour * 60, hour * 60 + 59 do
		local m = mine[minute]
		if m then down, value = down + m[1], value + m[3] end
	end
	if down > 0 then return down, value / down end
end

local function pruneFlow()
	local oldest, last = math.floor(time() / 60) - KEEP_DAYS * 1440, {}
	for id, minutes in pairs(db.flow) do
		local newest = 0
		for m in pairs(minutes) do
			if m < oldest then minutes[m] = nil else newest = math.max(newest, m) end
		end
		if newest == 0 then db.flow[id] = nil else last[#last + 1] = { newest, id } end
	end
	table.sort(last, function(a, b) return a[1] > b[1] end)
	for i = KEEP_ITEMS + 1, #last do db.flow[last[i][2]] = nil end
end

---------------------------------------------------------------- 화면

local STATUS = { [L.LIVE] = C.mine, [L.GEAR] = C.mine, [L.PARTIAL] = C.warn, [L.PAUSED] = C.price, [L.ERROR] = C.down, [L.SECRET] = C.down }

local function sellPrice()
	local mine = item and db.mine[item.id]
	if mine then return mine, true end
	if snap then
		local own
		for p in pairs(snap.own) do own = math.min(own or p, p) end
		if own then return own, true end
		if snap.stats then return snap.stats[2], false end
	end
end

-- 사용자가 정했거나 이미 올린 가격만. 계속 움직이는 실질 최저가로는 줄 위치를 말할 수 없다
local function myPrice()
	local price, mine = sellPrice()
	return mine and price or nil
end

local function vendorPrice() return item and select(11, C_Item.GetItemInfo(item.id)) end

local function buyLimit()
	local sell, vendor = sellPrice(), vendorPrice()
	if not (sell and vendor) then return end
	local limit = Core.maxBuy(sell, vendor, db.hours)
	return limit > 0 and limit or nil
end

local function dataAge()
	local d = PriceTapeData
	return d and math.max(0, math.floor((time() - d.time) / 60)) or nil
end

local function ago(minutes) return minutes < 60 and format(L.AGO_M, minutes) or format(L.AGO_H, math.floor(minutes / 60)) end

local function dayBefore()
	local hours = chart.history and chart.history.hours
	if not hours then return end
	local at = math.floor(time() / 3600) - 24
	for _, d in ipairs({ 0, -1, 1, -2, 2 }) do
		if hours[at + d] then return Core.main(hours[at + d]) end
	end
end

local function showInput()
	if frame.input:HasFocus() then return end
	local mine = item and db.mine[item.id]
	frame.input:SetText(mine and ns.num(mine):gsub(",", "") or "")
end

local function drawHeader()
	if not item then return end
	-- 처음 보는 아이템은 이름이 늦게 온다. 다음에 그릴 때 채워진다
	local name, _, _, _, _, _, _, _, _, icon = C_Item.GetItemInfo(item.id)
	frame.title:SetText(name or tostring(item.id))
	frame.icon:SetTexture(icon or 134400)

	local h = chart.history
	local now = snap and snap.stats and snap.stats[2]
	if not now and h then
		local newest = 0
		for i, r in pairs(h.hours or h.days) do
			if i > newest then newest, now = i, h.hours and Core.main(r) or r[4] end
		end
	end
	if now and ns.setUnit(now) then
		showInput()
		chart:draw()
	end
	frame.hero:SetText(now and ns.num(now) .. ns.coin(16) or "-")
	local before = now and dayBefore()
	local change = before and (now - before) / before * 100
	frame.change:SetText(change and format("%s %.1f%%", change >= 0 and "▲" or "▼", math.abs(change)) or "")
	frame.change:SetTextColor(unpack(change and change >= 0 and C.down or C.up))

	local minutes = dataAge()
	frame.age:SetText(minutes and ago(minutes) or "")
	frame.age:SetTextColor(unpack(minutes and minutes >= 180 and C.warn or C.ink3))
	frame.tag:SetText(ns.dataNote or h and (h.mixed and L.MIXED or not h.hours and chart.range ~= 30 and L.NO_HOURLY) or "")
end

local function setStatus(text)
	status = text
	ns.paintCircle(frame.live, STATUS[text] or C.ink3)
end

local function amount(n) return n < 10 and n > 0 and format("%.1f", math.max(0.1, n)) or comma(n) end

local function drawSales()
	local sold = chart.history and chart.history.sold
	local average, _, most = Core.sales(sold)
	frame.sold:SetText(average and (average > 0 and "~" or "") .. amount(average) or "-")
	local newest = 0
	for day in pairs(sold or {}) do newest = math.max(newest, day) end
	for i, bar in ipairs(frame.sales) do
		local day = newest - SALE_DAYS + i
		local r = sold and sold[day]
		bar.day, bar.value = r and day, r and r[1] / 100
		bar:SetShown(r ~= nil)
		if r then bar:SetHeight(math.max(1, most > 0 and bar.value / most * SALE_H or 1)) end
	end
end

local function drawFlow()
	local now = GetTime()
	local down, up, most = flow:buckets(now, COLUMNS)
	for i, c in ipairs(frame.columns) do
		c.up:SetHeight(math.max(1, up[i] / math.max(1, most) * 19))
		c.up:SetAlpha(up[i] > 0 and 1 or 0)
		c.down:SetHeight(math.max(1, down[i] / math.max(1, most) * 19))
		c.down:SetAlpha(down[i] > 0 and 1 or 0)
	end
	-- 힘겨루기: 내 가격이 있으면 그 이하에서만 센다
	local w = flow:window(now, myPrice())
	local sum = w.down + w.up
	local share = sum > 0 and w.down / sum or 0.5
	frame.tugDown:SetWidth(math.max(1, share * TUG - 1))
	frame.tugUp:SetWidth(math.max(1, (1 - share) * TUG - 1))
	frame.tugDown:SetAlpha(sum > 0 and 1 or 0.25)
	frame.tugUp:SetAlpha(sum > 0 and 1 or 0.25)
	frame.downText:SetText(comma(w.down))
	frame.upText:SetText(comma(w.up))
end

local function drawBook()
	local prices = snap and snap.prices or {}
	local limit, mine = buyLimit(), myPrice()
	scroll = math.max(0, math.min(scroll, #prices - ROWS))
	local levels = flow:window(GetTime()).levels
	local total, stock, reach = 0, 1, 1
	for i = 1, math.min(#prices, scroll + ROWS) do
		local q = snap.book[prices[i]]
		if i <= scroll then total = total + q else stock = math.max(stock, q) end
	end
	-- 빠진 물량이 아무리 많아도 남은 물량의 막대가 안 보일 만큼 줄지 않게 자른다
	for i = scroll + 1, math.min(#prices, scroll + ROWS) do
		local l = levels[prices[i]]
		reach = math.max(reach, snap.book[prices[i]] + math.min(stock, l and l[1] or 0))
	end
	frame.empty:SetText(#prices == 0 and (item and status or L.PICK) or "")
	for i = 1, ROWS do
		local row, p = frame.rows[i], prices[scroll + i]
		row:SetShown(p ~= nil)
		row.p = p
		if p then
			local q, own, l = snap.book[p], snap.own[p] or 0, levels[p] or { 0, 0 }
			total = total + q
			row.q, row.own, row.sum, row.l = q, own, total, l
			row.price:SetText(ns.num(p))
			local cheap, here = limit and p <= limit, mine == p
			row.price:SetTextColor(unpack((cheap or here) and C.gain or C.ink))
			row.cheap:SetShown(cheap and true or false)
			row.here:SetShown(here)
			row.qty:SetText(comma(q))
			local added = math.min(l[2], q - own)
			local x = BAR_X
			for _, part in ipairs({ { row.mine, own }, { row.base, q - own - added }, { row.added, added }, { row.gone, math.min(stock, l[1]) } }) do
				local t, n = part[1], part[2]
				t:SetShown(n > 0)
				if n > 0 then
					local w = math.max(2, n / reach * BAR_W)
					t:ClearAllPoints()
					t:SetPoint("LEFT", x, 0)
					t:SetWidth(w)
					x = x + w + 2
				end
			end
		end
	end
	frame.scrollMark:SetShown(#prices > ROWS)
	if #prices > ROWS then
		frame.scrollMark:SetHeight(math.max(12, ROWS / #prices * ROWS * ROW_H))
		frame.scrollMark:ClearAllPoints()
		frame.scrollMark:SetPoint("TOPRIGHT", -3, -scroll / #prices * ROWS * ROW_H)
	end
end

local function drawPosition()
	local limit = buyLimit()
	frame.buy:SetText(limit and "≤ " .. ns.num(limit) or "-")
	frame.coin:SetText(ns.coin(12))
	local mine = myPrice()
	-- 직접 넣은 값이 없으면 내 매물 가격을 흐리게 보여 준다
	frame.hint:SetText(mine and not db.mine[item.id] and not frame.input:HasFocus() and ns.num(mine) or "")
	local q = mine and snap and snap.stats and snap.full and Core.queue(snap, flow, mine, GetTime())
	frame.queue = q or nil
	frame.marker:SetShown(q and true or false)
	frame.ahead:SetText(q and comma(q.ahead) or "")
	if not q then
		frame.lane:SetWidth(1)
		frame.lane:SetAlpha(0)
		frame.eta:SetText("")
		return
	end
	local at = math.max(6, math.min(INNER - 6, q.ahead / snap.stats[6] * INNER))
	frame.lane:SetWidth(at)
	frame.lane:SetAlpha(1)
	frame.marker:ClearAllPoints()
	frame.marker:SetPoint("CENTER", frame.track, "LEFT", at, 0)
	frame.ahead:ClearAllPoints()
	frame.ahead:SetPoint("CENTER", frame.track, "LEFT", math.max(16, math.min(INNER - 16, at)), 14)
	frame.eta:SetText(q.measuring and L.MEASURING or not q.minutes and "▼ " .. L.LOSING
		or q.minutes < 90 and format(L.MINUTES, math.ceil(q.minutes)) or format(L.HOURS, q.minutes / 60))
	frame.eta:SetTextColor(unpack(q.measuring and C.ink3 or not q.minutes and C.warn or C.ink))
end

local function drawAll()
	if not frame:IsShown() then return end
	drawHeader()
	if db.collapsed then return end
	drawSales()
	drawFlow()
	drawBook()
	drawPosition()
	chart:setLive(snap and snap.full and snap.stats or nil, myPrice())
end

-- 바뀐 가격 줄을 잠깐 번쩍이고, 자료가 들어올 때마다 상태 점이 한 번 뛴다
local function animate(_, elapsed)
	beat = math.max(0, beat - elapsed * 1.5)
	frame.live:SetAlpha(0.45 + 0.55 * beat)
	local now = GetTime()
	for _, row in ipairs(frame.rows) do
		local f = row.p and flash[row.p]
		local age = f and now - f[1] or 9
		if age < FLASH then
			ns.paint(row.flash, f[2] < 0 and C.down or C.up, 0.38 * (1 - age / FLASH))
			row.flash:Show()
		else
			row.flash:Hide()
		end
	end
end

local function setItem(id, key, sorts)
	if item and item.id == id and item.key.itemSuffix == key.itemSuffix then
		item.key, item.sorts = key, sorts
		return
	end
	item = { id = id, key = key, sorts = sorts }
	snap, flow, flash, scroll, sentAt = nil, Core.newFlow(), {}, 0, nil
	setStatus(L.LOADING)
	chart:setItem(history(), seenInHour)
	drawAll()
	showInput()
end

---------------------------------------------------------------- 호가 읽기

local function finish(book, own, full, top)
	sentAt, beat = nil, 1
	if not next(book) then
		snap = nil
		flow:reset()
		setStatus(L.EMPTY)
		return drawAll()
	end
	local stats, prices = Core.stats(book)
	snap = { book = book, own = own, full = full, top = top, gear = item.gear, stats = stats, prices = prices, at = GetTime() }
	local changes = flow:push(snap)
	if changes then
		record(changes)
		for _, c in ipairs(changes) do flash[c[1]] = { snap.at, c[2] } end
	end
	setStatus(not full and L.PARTIAL or item.gear and L.GEAR or L.LIVE)
	drawAll()
end

local function hidden()
	snap, sentAt = nil, nil
	setStatus(L.SECRET)
	flow:reset()
	drawAll()
end

local function readCommodity(id)
	local n = C_AuctionHouse.GetNumCommoditySearchResults(id)
	if secret(n) then return hidden() end
	local book, own, top = {}, {}, 0
	for i = 1, n or 0 do
		local r = C_AuctionHouse.GetCommoditySearchResultInfo(id, i)
		if r then
			if secret(r.unitPrice) or secret(r.quantity) then return hidden() end
			book[r.unitPrice] = (book[r.unitPrice] or 0) + r.quantity
			local mine = r.numOwnerItems
			if mine and not secret(mine) and mine > 0 then own[r.unitPrice] = (own[r.unitPrice] or 0) + mine end
			top = math.max(top, r.unitPrice)
		end
	end
	finish(book, own, C_AuctionHouse.HasFullCommoditySearchResults(id), top)
end

local function readItem(key)
	item.gear = true
	local n = C_AuctionHouse.GetNumItemSearchResults(key)
	if secret(n) then return hidden() end
	local book, own, top = {}, {}, 0
	for i = 1, n or 0 do
		local r = C_AuctionHouse.GetItemSearchResultInfo(key, i)
		if r then
			if secret(r.buyoutAmount) or secret(r.quantity) then return hidden() end
			if r.buyoutAmount and r.buyoutAmount > 0 then      -- 입찰 전용은 뺀다
				local q = math.max(1, r.quantity or 1)
				local p = r.buyoutAmount      -- 같은 물건이 묶여 와도 1개 값이다
				book[p] = (book[p] or 0) + q
				if r.containsOwnerItem and not secret(r.containsOwnerItem) then own[p] = (own[p] or 0) + q end
				top = math.max(top, p)
			end
		end
	end
	finish(book, own, C_AuctionHouse.HasFullItemSearchResults(key), top)
end

---------------------------------------------------------------- 조회

local function foreignQuery(key, sorts)
	if ours or type(key) ~= "table" or secret(key) or secret(key.itemID) then return end
	foreignAt = GetTime()
	pending = { id = key.itemID, key = key, sorts = sorts, at = foreignAt }
end

local function settle()
	if not pending or GetTime() - pending.at < SETTLE then return end
	local p = pending
	pending = nil
	local changed = not item or item.id ~= p.id or item.key.itemSuffix ~= p.key.itemSuffix
	setItem(p.id, p.key, p.sorts)
	if not changed then return end
	-- 그 창이 받은 결과가 이미 와 있으면 다시 조회하지 않고 바로 쓴다
	if (C_AuctionHouse.GetNumCommoditySearchResults(p.id) or 0) > 0 then
		readCommodity(p.id)
	elseif (C_AuctionHouse.GetNumItemSearchResults(p.key) or 0) > 0 then
		readItem(p.key)
	end
end

local function poll()
	if not (ahOpen and item and frame:IsShown()) or db.collapsed then return end
	local now = GetTime()
	-- 장비는 목록에서 한 줄을 골라 사므로, 자꾸 새로 고치면 고른 줄이 풀릴 수 있어 한 번만 조회한다
	if item.gear and snap then return end
	if now < busyUntil then return status ~= L.ERROR and setStatus(L.PAUSED) or nil end
	if now - lastPoll < POLL or now - foreignAt < YIELD then return end
	if sentAt and now - sentAt < 10 then return end
	if not C_AuctionHouse.IsThrottledMessageSystemReady() then return setStatus(L.WAIT) end
	lastPoll, sentAt, ours = now, now, true
	local ok, err = pcall(C_AuctionHouse.SendSearchQuery, item.key, item.sorts or {}, true)
	ours = false
	if not ok then
		log("조회 오류: " .. tostring(err))
		sentAt, busyUntil = nil, now + 30
		setStatus(L.ERROR)
	end
end

-- 사용자가 사고 올리는 동안 끼어들면 확인 창의 가격이나 목록이 흔들릴 수 있다
local function busy(seconds)
	return function() busyUntil = math.max(busyUntil, GetTime() + seconds) end
end

local function free() busyUntil = GetTime() + 1 end

---------------------------------------------------------------- 창 만들기

local function layout()
	frame.body:SetShown(not db.collapsed)
	frame:SetHeight(db.collapsed and 50 or HEIGHT)
	frame.fold.label:SetText(db.collapsed and "+" or "-")
end

local function place()
	frame:ClearAllPoints()
	if db.pos then
		return frame:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", db.pos[1], db.pos[2])
	end
	-- 다른 애드온이 기본 창을 화면 밖으로 밀어 둔 경우에는 화면 오른쪽에 둔다
	local right = AuctionHouseFrame and AuctionHouseFrame:GetRight()
	if right and right > 200 and right + 100 < UIParent:GetWidth() then
		frame:SetPoint("TOPLEFT", AuctionHouseFrame, "TOPRIGHT", 8, 0)
	else
		frame:SetPoint("RIGHT", UIParent, "RIGHT", -20, 0)
	end
end

local function dropItem()
	local kind, id = GetCursorInfo()
	if kind ~= "item" then return end
	ClearCursor()
	pending = nil
	setItem(id, C_AuctionHouse.MakeItemKey(id), {})
end

local function setMine(price)
	if not item then return end
	db.mine[item.id] = price
	frame.input:ClearFocus()
	showInput()
	drawAll()
end

local function zone(parent, x, y, width, height)
	local z = CreateFrame("Frame", nil, parent)
	z:SetPoint("TOPLEFT", x, y)
	z:SetSize(width, height)
	return z
end

local function buildHeader()
	frame.icon = frame:CreateTexture(nil, "ARTWORK")
	frame.icon:SetSize(32, 32)
	frame.icon:SetPoint("TOPLEFT", PAD, -9)
	frame.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
	frame.title = ns.text(frame, 11, C.ink2, "TOPLEFT", PAD + 40, -8, 170)
	frame.title:SetText(L.PICK)
	frame.hero = ns.text(frame, 20, C.ink, "TOPLEFT", PAD + 40, -22)
	frame.change = ns.text(frame, 11, C.ink2, "TOPLEFT", PAD + 140, -28)
	local hero = zone(frame, PAD, -8, 200, 36)
	ns.tip(hero, L.HERO, function(add) add(L.HERO_TIP) end)
	hero:SetScript("OnMouseUp", dropItem)
	hero:SetScript("OnReceiveDrag", dropItem)
	hero:RegisterForDrag("LeftButton")
	hero:SetScript("OnDragStart", function() frame:StartMoving() end)
	hero:SetScript("OnDragStop", function() frame:GetScript("OnDragStop")(frame) end)

	ns.button(frame, "×", 20, 20, "TOPRIGHT", -6, -6, function() frame:Hide() end)
	frame.fold = ns.button(frame, "-", 20, 20, "TOPRIGHT", -26, -6, function()
		db.collapsed = not db.collapsed
		flow:reset()
		layout()
		drawAll()
	end)
	local dot = zone(frame, WIDTH - 66, -6, 18, 20)
	frame.live = ns.circle(dot, "ARTWORK", 8, C.ink3)
	frame.live:SetPoint("CENTER", 0, 0)
	ns.tip(dot, function() return status ~= "" and status or L.PICK end, function() end)
end

local function buildChart(body)
	frame.ranges = {}
	for i, r in ipairs({ { 30, L.D30 }, { 7, L.D7 }, { 1, L.D1 } }) do
		frame.ranges[r[1]] = ns.button(body, r[2], 36, 18, "TOPRIGHT", -8 - (i - 1) * 38, -30, function()
			db.range = r[1]
			for days, b in pairs(frame.ranges) do b:setActive(days == r[1]) end
			chart:setRange(r[1])
			drawAll()
		end)
		frame.ranges[r[1]]:setActive(r[1] == db.range)
	end
	chart = ns.newChart(body, INNER, 176)
	chart.frame:SetPoint("TOPLEFT", PAD, -54)
	chart.range = db.range
	frame.tag = ns.text(chart.frame, 10, C.ink3, "TOPLEFT", 0, 0)
	local age = zone(chart.frame, INNER - 46, -162, 46, 14)
	frame.age = ns.text(age, 10, C.ink3, "RIGHT", 0, 0)
	ns.tip(age, L.SOURCE, function(add)
		local minutes = dataAge()
		add(minutes and format(L.AGO, ago(minutes)) or L.NO_HISTORY)
	end)
end

local function buildSales(body, y)
	local z = zone(body, PAD, y, INNER, SALE_H)
	local label = ns.text(z, 11, C.ink3, "LEFT", 0, 0)
	label:SetText(L.PER_DAY)
	frame.sold = ns.text(z, 15, C.ink, "LEFT", 38, 0, 110)
	frame.sales = {}
	local step = (INNER - 150) / SALE_DAYS
	for i = 1, SALE_DAYS do
		local bar = ns.box(z, "ARTWORK", i == SALE_DAYS and C.ink2 or C.stock)
		bar:SetPoint("BOTTOMLEFT", 150 + (i - 1) * step, 0)
		bar:SetSize(step - 3, 1)
		bar:Hide()
		frame.sales[i] = bar
	end
	ns.tip(z, L.SALES, function(add)
		local _, days = Core.sales(chart.history and chart.history.sold)
		if not days then return add(L.NO_HISTORY) end
		for _, bar in ipairs(frame.sales) do
			if bar.day then add(date("!" .. L.DAY, bar.day * 86400), amount(bar.value)) end
		end
		add(format(L.SALES_TIP, days))
	end)
end

local function buildFlow(body, y)
	local z = zone(body, PAD, y, INNER, 40)
	ns.tip(z, L.FLOW, function(add)
		local mine = myPrice()
		local w = flow:window(GetTime(), mine)
		if mine then add(format(L.UPTO, ns.num(mine))) end
		add("|cfff0616d" .. L.DOWN .. "|r", comma(w.down) .. (w.average and " @ " .. ns.num(w.average) or ""))
		add("|cff5b9bff" .. L.UP .. "|r", comma(w.up))
		add(L.CANCELS)
	end)
	local axis = ns.box(z, "BACKGROUND", C.edge, 0.8)
	axis:SetPoint("LEFT", 0, 0)
	axis:SetSize(INNER, 1)
	frame.columns = {}
	local step = INNER / COLUMNS
	for i = 1, COLUMNS do
		local up, down = ns.box(z, "ARTWORK", C.up), ns.box(z, "ARTWORK", C.down)
		up:SetPoint("TOPLEFT", (i - 1) * step, -21)
		up:SetSize(step - 2, 1)
		down:SetPoint("BOTTOMLEFT", (i - 1) * step, 21)
		down:SetSize(step - 2, 1)
		frame.columns[i] = { up = up, down = down }
	end
	-- 빨강이 길면 사 가는 힘이, 파랑이 길면 올리는 힘이 세다
	local t = zone(body, PAD, y - 44, INNER, 14)
	frame.downText = ns.text(t, 12, C.ink, "LEFT", 0, 0, 48)
	frame.upText = ns.text(t, 12, C.ink, "RIGHT", 0, 0, 48, "RIGHT")
	frame.tugDown, frame.tugUp = ns.box(t, "ARTWORK", C.down), ns.box(t, "ARTWORK", C.up)
	frame.tugDown:SetPoint("LEFT", 50, 0)
	frame.tugUp:SetPoint("RIGHT", -50, 0)
	frame.tugDown:SetSize(1, 6)
	frame.tugUp:SetSize(1, 6)
end

local function buildRow(list, i)
	local row = CreateFrame("Button", nil, list)
	row:SetPoint("TOPLEFT", 0, -(i - 1) * ROW_H)
	row:SetSize(WIDTH, ROW_H)
	row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	row.here = ns.box(row, "BACKGROUND", C.mine, 0.16)
	row.here:SetAllPoints()
	row.flash = ns.box(row, "BORDER", C.up, 0)
	row.flash:SetAllPoints()
	row.cheap = ns.box(row, "ARTWORK", C.mine)
	row.cheap:SetPoint("LEFT", 0, 0)
	row.cheap:SetSize(3, ROW_H - 2)
	row.price = ns.text(row, 12, C.ink, "LEFT", PAD, 0, 56)
	row.qty = ns.text(row, 11, C.ink2, "RIGHT", -PAD, 0, 46, "RIGHT")
	row.mine, row.base = ns.box(row, "ARTWORK", C.mine), ns.box(row, "ARTWORK", C.stock)
	row.added, row.gone = ns.box(row, "ARTWORK", C.up), ns.box(row, "ARTWORK", C.down, 0.45)
	for _, t in ipairs({ row.mine, row.base, row.added, row.gone }) do t:SetSize(1, ROW_H - 7) end
	ns.tip(row, function() return ns.num(row.p) end, function(add)
		add(L.QTY, comma(row.q))
		if row.own > 0 then add("|cff35d07f" .. L.OWN .. "|r", comma(row.own)) end
		add(L.TOTAL, comma(row.sum))
		if row.l[1] > 0 then add("|cfff0616d" .. L.DOWN .. "|r", comma(row.l[1])) end
		if row.l[2] > 0 then add("|cff5b9bff" .. L.UP .. "|r", comma(row.l[2])) end
		add(L.CLICK)
		if db.mine[item.id] then add(L.CLEAR) end
	end)
	row:SetScript("OnClick", function(_, b) setMine(b == "LeftButton" and row.p or nil) end)
	row:Hide()
	return row
end

local function buildBook(body, y)
	local list = zone(body, 0, y, WIDTH, ROWS * ROW_H)
	list:EnableMouseWheel(true)
	list:SetScript("OnMouseWheel", function(_, delta)
		scroll = scroll - delta * 3
		drawBook()
	end)
	frame.empty = ns.text(list, 12, C.ink3, "CENTER", 0, 0)
	frame.scrollMark = ns.box(list, "ARTWORK", C.edge)
	frame.scrollMark:SetSize(2, 12)
	frame.rows = {}
	for i = 1, ROWS do frame.rows[i] = buildRow(list, i) end
end

local function buildPosition(body, y)
	local z = zone(body, PAD, y, INNER, 28)
	frame.track = zone(z, 0, -18, INNER, 6)
	local back = ns.box(frame.track, "BACKGROUND", C.raised)
	back:SetAllPoints()
	frame.lane = ns.box(frame.track, "ARTWORK", C.stock)
	frame.lane:SetPoint("LEFT", 0, 0)
	frame.lane:SetSize(1, 6)
	frame.marker = ns.circle(frame.track, "OVERLAY", 12, C.mine)
	frame.marker:SetPoint("CENTER", 0, 0)
	frame.ahead = ns.text(frame.track, 11, C.ink, "CENTER", 0, 14)
	ns.tip(z, L.QUEUE, function(add)
		local q = frame.queue
		if not q then return add(L.MINE_TIP) end
		add(L.QUEUE, comma(q.ahead))
		add("|cfff0616d" .. L.DOWN .. "|r", format(L.PER_MIN, q.down))
		add("|cff5b9bff" .. L.UP .. "|r", format(L.PER_MIN, q.up))
		add(q.minutes and L.ETA_TIP or q.measuring and L.MEASURING or L.LOSING_TIP)
	end)

	y = y - 38
	local field = zone(body, PAD, y, 104, 26)
	ns.box(field, "BACKGROUND", C.raised):SetAllPoints()
	local strip = ns.box(field, "ARTWORK", C.mine)
	strip:SetPoint("LEFT", 0, 0)
	strip:SetSize(3, 26)
	local input = CreateFrame("EditBox", nil, field)
	input:SetPoint("LEFT", 10, 0)
	input:SetSize(70, 22)
	ns.setFont(input, 14)
	input:SetTextColor(C.ink[1], C.ink[2], C.ink[3])
	input:SetAutoFocus(false)
	input:SetMaxLetters(12)
	input:SetScript("OnEnterPressed", function(box) setMine(Core.parsePrice(box:GetText(), ns.div)) end)
	input:SetScript("OnEscapePressed", function(box)
		box:ClearFocus()
		showInput()
	end)
	ns.tip(input, L.MINE, function(add) add(L.MINE_TIP) end)
	input:SetScript("OnEditFocusGained", function() frame.hint:SetText("") end)
	frame.input = input
	frame.hint = ns.text(field, 14, C.ink3, "LEFT", 10, 0)
	frame.coin = ns.text(field, 12, C.ink, "RIGHT", -6, 0)

	local eta = zone(body, PAD + 112, y, 104, 26)
	frame.eta = ns.text(eta, 16, C.ink, "CENTER", 0, 0)
	ns.tip(eta, L.QUEUE, function(add) add(L.ETA_TIP) end)

	local buy = zone(body, WIDTH - PAD - 164, y, 124, 26)
	ns.box(buy, "BACKGROUND", C.mine, 0.16):SetAllPoints()
	frame.buy = ns.text(buy, 14, C.gain, "CENTER", 0, 0)
	ns.tip(buy, L.BUY, function(add)
		local sell, vendor = sellPrice(), vendorPrice()
		if not vendor then return add(L.NO_VENDOR) end
		if not sell then return end
		add(L.SELL_AT, ns.num(sell))
		add(L.CUT, "-" .. ns.num(sell * Core.CUT))
		add(L.DEPOSIT, "-" .. ns.num(Core.deposit(vendor, db.hours)))
	end)
	local duration
	duration = ns.button(body, format(L.DURATION, db.hours), 34, 26, "TOPRIGHT", -PAD, y, function()
		db.hours = db.hours == 2 and 8 or db.hours == 8 and 24 or 2
		duration.label:SetText(format(L.DURATION, db.hours))
		drawAll()
	end)
	ns.tip(duration, L.DEPOSIT, function(add) add(L.DURATION_TIP) end)
	return y - 26
end

local function build()
	frame = CreateFrame("Frame", "PriceTapeFrame", UIParent)
	frame:SetFrameStrata("HIGH")
	ns.box(frame, "BACKGROUND", C.edge):SetAllPoints()
	local back = frame:CreateTexture(nil, "BACKGROUND", nil, 1)
	ns.paint(back, C.surface)
	back:SetPoint("TOPLEFT", 1, -1)
	back:SetPoint("BOTTOMRIGHT", -1, 1)
	frame.back = back
	frame:SetClampedToScreen(true)
	frame:SetMovable(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:SetScript("OnDragStart", frame.StartMoving)
	frame:SetScript("OnDragStop", function()
		frame:StopMovingOrSizing()
		db.pos = { frame:GetLeft(), frame:GetTop() }
		place()
	end)
	frame:SetScript("OnReceiveDrag", dropItem)
	frame:SetScript("OnMouseUp", dropItem)
	frame:SetScript("OnUpdate", animate)

	local body = zone(frame, 0, 0, WIDTH, 10)
	frame.body = body
	buildHeader()
	buildChart(body)
	buildSales(body, -238)
	buildFlow(body, -264)
	buildBook(body, -330)
	HEIGHT = -buildPosition(body, -330 - ROWS * ROW_H - 6) + PAD
	frame:SetSize(WIDTH, HEIGHT)
	layout()
	frame:Hide()
end

---------------------------------------------------------------- 이벤트

local handlers = {
	PLAYER_LOGIN = function()
		PriceTapeDB = PriceTapeDB or {}
		db = PriceTapeDB
		db.log, db.flow, db.mine = db.log or {}, db.flow or {}, db.mine or {}
		db.range, db.hours = db.range or 1, db.hours or 8
		loginAt = time()
		pruneFlow()
		build()
		for _, name in ipairs({ "SendSearchQuery", "SendSellSearchQuery" }) do
			if C_AuctionHouse[name] then hooksecurefunc(C_AuctionHouse, name, foreignQuery) end
		end
		for name, seconds in pairs({ StartCommoditiesPurchase = 20, ConfirmCommoditiesPurchase = 10, PlaceBid = 3, PostItem = 3, PostCommodity = 3, CancelAuction = 3 }) do
			if C_AuctionHouse[name] then hooksecurefunc(C_AuctionHouse, name, busy(seconds)) end
		end
		if C_AuctionHouse.CancelCommoditiesPurchase then hooksecurefunc(C_AuctionHouse, "CancelCommoditiesPurchase", free) end
		C_Timer.NewTicker(0.5, function()
			if not ahOpen then return end
			settle()
			poll()
		end)
		C_Timer.NewTicker(30, function()
			if not ahOpen then return end
			local d = PriceTapeData
			if d and time() - d.time > 4500 and time() - slotAt > 900 and loadData() then
				chart:setItem(history(), seenInHour)
			end
			drawAll()
		end)
	end,
	AUCTION_HOUSE_SHOW = function()
		ahOpen = true
		if slot == 0 then loadData() end
		place()
		C_Timer.After(0, place)          -- 기본 경매장 창이 이 이벤트 뒤에 만들어지는 경우
		frame:Show()
		if item then chart:setItem(history(), seenInHour) end
		drawAll()
	end,
	AUCTION_HOUSE_CLOSED = function()
		ahOpen, pending, sentAt = false, nil, nil
		flow:reset()
		frame:Hide()
	end,
	COMMODITY_SEARCH_RESULTS_UPDATED = function(id)
		if item and not secret(id) and id == item.id then readCommodity(id) end
	end,
	ITEM_SEARCH_RESULTS_UPDATED = function(key)
		if item and type(key) == "table" and not secret(key) and key.itemID == item.id and key.itemSuffix == item.key.itemSuffix then readItem(key) end
	end,
	COMMODITY_PURCHASE_SUCCEEDED = free,
	COMMODITY_PURCHASE_FAILED = free,
}

local events = CreateFrame("Frame")
for event in pairs(handlers) do
	-- 클라이언트에 없는 이벤트를 등록하면 오류로 애드온 전체가 멈춘다
	if not pcall(events.RegisterEvent, events, event) then handlers[event] = nil end
end
events:SetScript("OnEvent", function(_, event, ...) handlers[event](...) end)

SLASH_PRICETAPE1 = "/pt"
SLASH_PRICETAPE2 = "/pricetape"
SlashCmdList.PRICETAPE = function(msg)
	if strtrim(msg or "") == "reset" then db.pos = nil end
	place()
	frame:SetShown(msg ~= "" or not frame:IsShown())
	drawAll()
end
