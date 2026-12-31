local _, ns = ...
local Core, L, C = ns.Core, ns.L, ns.C

local RIGHT, BOTTOM, QTY = 48, 16, 26      -- 가격표, 날짜 눈금, 수량 막대가 차지하는 크기
local AREA = 2                             -- 면을 채우는 기둥 너비

local Chart = {}
Chart.__index = Chart

local function pool(create)
	local items, used = {}, 0
	return {
		get = function()
			used = used + 1
			items[used] = items[used] or create()
			items[used]:Show()
			return items[used]
		end,
		reset = function()
			for i = 1, used do items[i]:Hide() end
			used = 0
		end,
	}
end

function ns.newChart(parent, width, height)
	local f = CreateFrame("Frame", nil, parent)
	f:SetSize(width, height)
	f:EnableMouse(true)
	f:EnableMouseWheel(true)
	local self = setmetatable({ frame = f, w = width - RIGHT, h = height - BOTTOM, mode = "hour", count = 24, back = 0 }, Chart)
	self.fills = pool(function()
		local t = f:CreateTexture(nil, "BORDER")
		t:SetColorTexture(1, 1, 1, 1)
		local r, g, b = C.price[1], C.price[2], C.price[3]
		t:SetGradient("VERTICAL", CreateColor(r, g, b, 0.02), CreateColor(r, g, b, 0.34))
		return t
	end)
	self.rects = pool(function() return f:CreateTexture(nil, "ARTWORK") end)
	self.lines = pool(function() return f:CreateLine(nil, "ARTWORK", nil, 2) end)
	self.dots = pool(function() return ns.circle(f, "OVERLAY", 8, C.ink) end)
	self.tags = pool(function() return f:CreateTexture(nil, "OVERLAY") end)
	self.labels = pool(function() return ns.text(f, 10, C.ink3, "CENTER", 0, 0) end)
	self.note = ns.text(f, 12, C.ink3, "CENTER", -RIGHT / 2, 10)

	self.cross = ns.box(f, "OVERLAY", C.ink, 0.25)
	self.cross:Hide()
	self.pin = ns.circle(f, "OVERLAY", 9, C.ink)
	self.pin:Hide()
	local tip = CreateFrame("Frame", nil, f)
	tip:SetFrameLevel(f:GetFrameLevel() + 5)
	local edge, back = ns.box(tip, "BACKGROUND", C.edge), ns.box(tip, "BORDER", C.raised)
	edge:SetAllPoints()
	back:SetPoint("TOPLEFT", 1, -1)
	back:SetPoint("BOTTOMRIGHT", -1, 1)
	tip.back = back
	tip.text = ns.text(tip, 11, C.ink, "TOPLEFT", 8, -7)
	tip.text:SetSpacing(2)
	tip:Hide()
	self.tip = tip

	f:SetScript("OnMouseWheel", function(_, delta) self:zoom(delta) end)
	f:SetScript("OnMouseDown", function(_, button)
		if button == "LeftButton" then self.dragX, self.dragBack = self:cursor(), self.back end
	end)
	f:SetScript("OnMouseUp", function() self.dragX = nil end)
	f:SetScript("OnLeave", function() self:leave() end)
	f:SetScript("OnHide", function() self:leave() end)
	f:SetScript("OnEnter", function() f:SetScript("OnUpdate", function() self:hover() end) end)
	return self
end

function Chart:unhover()
	self.hoverSlot = nil
	self.cross:Hide()
	self.pin:Hide()
	self.tip:Hide()
end

function Chart:leave()
	self.frame:SetScript("OnUpdate", nil)
	self.dragX = nil
	self:unhover()
end

function Chart:cursor()
	return GetCursorPosition() / self.frame:GetEffectiveScale() - (self.frame:GetLeft() or 0)
end

-- history: Core.decode 결과나 nil. seen: 시 -> 빠진 수량, 평균가
function Chart:setItem(history, seen)
	self.history, self.seen, self.live = history, seen, nil
	self:setRange(self.range or 1)
end

function Chart:setRange(days)
	self.range = days
	local h = self.history
	-- 시간별 자료가 없는 품목은 봉만 보여 준다. 고른 기간은 기억해 두고 다음 아이템에 쓴다
	self.mode = (days == 30 or (h and not h.hours)) and "day" or "hour"
	self.count = self.mode == "day" and 30 or days * 24
	self.back = 0
	self:draw()
end

function Chart:setLive(stats, mine)
	self.live, self.mine = stats, mine
	self:draw()
end

function Chart:lastSlot()
	if self.mode == "day" then return math.floor((time() + ns.dayOffset) / 86400) end
	return math.floor(time() / 3600)
end

function Chart:limit() return self.mode == "day" and 30 or 168 end

function Chart:clamp()
	self.count = math.max(6, math.min(self:limit(), self.count))
	self.back = math.max(0, math.min(self:limit() - self.count, self.back))
end

function Chart:zoom(delta)
	local at = math.max(0, math.min(1, self:cursor() / self.w))
	local anchor = self.back + (1 - at) * self.count
	local step = math.max(1, math.floor(self.count * 0.2 + 0.5))
	self.count = self.count + (delta > 0 and -step or step)
	self:clamp()
	self.back = math.floor(anchor - (1 - at) * self.count + 0.5)
	self:clamp()
	self:draw()
end

function Chart:rect(color, alpha, x, y, w, h, from)
	local t = (from or self.rects).get()
	ns.paint(t, color, alpha)
	t:ClearAllPoints()
	t:SetPoint("BOTTOMLEFT", x, y)
	t:SetSize(math.max(1, w), math.max(1, h))
end

function Chart:line(color, alpha, x1, y1, x2, y2, thick)
	local l = self.lines.get()
	l:SetColorTexture(color[1], color[2], color[3], alpha)
	l:SetThickness(thick)
	l:SetStartPoint("BOTTOMLEFT", self.frame, x1, y1)
	l:SetEndPoint("BOTTOMLEFT", self.frame, x2, y2)
end

function Chart:dot(size, color, x, y)
	local d = self.dots.get()
	d:SetVertexColor(color[1], color[2], color[3])
	d:SetSize(size, size)
	d:ClearAllPoints()
	d:SetPoint("CENTER", self.frame, "BOTTOMLEFT", x, y)
end

function Chart:label(text, color, x, y)
	local s = self.labels.get()
	s:ClearAllPoints()
	s:SetPoint("CENTER", self.frame, "BOTTOMLEFT", x, y)
	s:SetText(text)
	s:SetTextColor(color[1], color[2], color[3])
end

function Chart:tag(color, value, y)
	self:rect(color, 1, self.w + 2, y - 8, RIGHT - 2, 16, self.tags)
	self:label(ns.num(value), C.ink, self.w + 2 + (RIGHT - 2) / 2, y)
end

function Chart:rows()
	local h = self.history
	return h and (self.mode == "day" and h.days or h.hours) or nil
end

function Chart:draw()
	for _, p in ipairs({ self.fills, self.rects, self.lines, self.dots, self.tags, self.labels }) do p.reset() end
	self:clamp()
	self:unhover()
	self.y = nil
	local rows, day = self:rows() or {}, self.mode == "day"
	local last = self:lastSlot() - self.back
	local first = last - self.count + 1
	local live = self.back == 0 and self.live or nil

	-- 가장 높고 낮은 곳은 실질 최저가로 잡는다
	local lo, hi, most, usual = math.huge, 0, 0, {}
	local top, bottom
	for i = first, last do
		local r = rows[i]
		if r then
			local high, low = day and r[2] or Core.main(r), day and r[3] or Core.main(r)
			usual[#usual + 1] = high
			if high > hi then hi, top = high, i end
			if low < lo then lo, bottom = low, i end
			most = math.max(most, day and r[5] or r[6])
		end
	end
	local peak, dip = hi, lo
	-- 잠깐 튄 값에 맞추면 평소 움직임이 바닥에 눌린다. 넘치는 값은 위쪽 끝에 붙고 마우스로 확인한다
	if #usual > 0 then
		table.sort(usual)
		hi = math.min(hi, usual[math.ceil(#usual * 0.95)] * 1.25)
	end
	if live then lo, hi = math.min(lo, live[2]), math.max(hi, live[2]) end
	self.note:SetText(hi == 0 and (ns.dataNote or L.NO_HISTORY) or "")
	if hi == 0 then return end
	local pad = hi > lo and (hi - lo) * 0.14 or math.max(1, hi * 0.05)
	lo, hi = math.max(0, lo - pad), hi + pad

	local slotW, floor = self.w / self.count, BOTTOM + QTY + 6
	local tall = self.h + BOTTOM - floor
	local function x(i) return (i - first + 0.5) * slotW end
	local function y(v) return floor + math.max(0, math.min(1, (v - lo) / (hi - lo))) * tall end
	self.y = y

	for g = 0, 2 do self:rect(C.edge, 0.45, 0, floor + tall * g / 2, self.w, 1) end
	local gap = slotW > 5 and 2 or 0
	local barW = math.min(24, slotW - gap)

	local seen
	for i = first, last do
		local r = rows[i]
		if r then
			-- 두 시간까지 빠진 곳은 흐린 선으로 잇고, 더 길면 비워 둔다
			local from = seen and i - seen <= 3 and seen or nil
			local prev, solid = from and rows[from], from == i - 1
			seen = i
			local q = day and r[5] or r[6]      -- 0은 수량 기록이 없는 때
			if q > 0 then self:rect(C.stock, 0.55, x(i) - barW / 2, BOTTOM, barW, q / math.max(1, most) * QTY) end
			if day then
				local c = r[4] >= r[1] and C.down or C.up      -- 봉은 한국식: 오르면 빨강, 내리면 파랑
				self:rect(c, 0.8, x(i) - 0.5, y(r[3]), 1, y(r[2]) - y(r[3]))
				self:rect(c, 1, x(i) - barW / 2, y(math.min(r[1], r[4])), barW, math.max(2, math.abs(y(r[4]) - y(r[1]))))
			else
				if prev then
					local x1, x2, y1, y2 = x(from), x(i), y(Core.main(prev)), y(Core.main(r))
					local steps = math.max(1, math.floor((x2 - x1) / AREA + 0.5))
					for s = 0, steps - 1 do
						local t = self.fills.get()
						t:ClearAllPoints()
						t:SetPoint("BOTTOMLEFT", x1 + (x2 - x1) * s / steps, floor)
						t:SetSize((x2 - x1) / steps, math.max(1, y1 + (y2 - y1) * (s + 0.5) / steps - floor))
					end
					if prev[3] > 0 and r[3] > 0 and prev[3] <= hi and r[3] <= hi then self:line(C.ink3, solid and 0.7 or 0.35, x1, y(prev[3]), x2, y(r[3]), 1) end
					self:line(C.price, solid and 1 or 0.45, x1, y1, x2, y2, 2)
				elseif not (rows[i + 1] or rows[i + 2] or rows[i + 3]) then
					self:dot(4, C.price, x(i), y(Core.main(r)))
				end
			end
		end
	end

	-- 숫자는 가장 높은 곳, 낮은 곳, 지금만 적는다
	local function mark(i, v, above)
		local at = math.max(18, math.min(self.w - 18, x(i)))
		if not day then self:dot(5, C.ink2, x(i), y(v)) end
		self:label(ns.num(v), C.ink2, at, math.min(BOTTOM + self.h - 5, y(v) + (above and 11 or -11)))
	end
	if top then mark(top, peak, true) end
	if bottom and bottom ~= top then mark(bottom, dip, false) end

	for n = 0, 2 do
		local i = first + math.floor((self.count - 1) * (n + 0.5) / 3 + 0.5)
		local form = day and L.DAY or self.count <= 30 and L.HOUR or L.DATE
		self:label(day and date("!" .. form, i * 86400) or date(form, i * 3600), C.ink3, x(i), 6)
	end

	local newest = rows[last]
	local now = live and live[2] or newest and (day and newest[4] or Core.main(newest))
	local nowY = now and y(now)
	local nowTag = nowY
	if self.mine then
		local my = y(self.mine)
		for dash = 0, self.w - 6, 10 do self:rect(C.mine, 0.8, dash, my, 6, 1) end
		-- 두 가격표가 겹치면 벌리되 차트 밖으로는 나가지 않게 한다
		if nowY and math.abs(my - nowY) < 17 then
			local ceiling, bottomEdge = BOTTOM + self.h - 8, floor + 8
			if self.mine >= now then
				my = math.min(ceiling, nowY + 17)
				nowTag = my - 17
			else
				my = math.max(bottomEdge, nowY - 17)
				nowTag = my + 17
			end
		end
		self:tag(C.mine, self.mine, my)
	end
	if now then
		self:tag(C.price, now, nowTag)
		if not day then
			self:dot(12, C.surface, self.w - 4, nowY)
			self:dot(8, C.price, self.w - 4, nowY)
		end
	end
end

function Chart:describe(slot)
	local r = (self:rows() or {})[slot]
	local out = { "|cffa8b0bf" .. (self.mode == "day" and date("!" .. L.DAY, slot * 86400) or date(L.DATE, slot * 3600)) .. "|r" }
	local function add(name, value) out[#out + 1] = "|cffa8b0bf" .. name .. "|r  " .. value end
	if not r then
		out[#out + 1] = L.NO_HISTORY
	elseif self.mode == "day" then
		add(L.OPEN, ns.num(r[1])) add(L.HIGH, ns.num(r[2])) add(L.LOW, ns.num(r[3])) add(L.CLOSE, ns.num(r[4]))
		if r[5] > 0 then add(L.QTY, ns.comma(r[5])) end
	else
		if r[5] > 0 then add(L.MAX, ns.num(r[5])) end
		if r[3] > 0 then add(L.P50, ns.num(r[3])) end
		if r[2] > 0 then add(L.P10, "|cffe8a92b" .. ns.num(r[2]) .. "|r") end
		add(L.MIN, ns.num(r[1]))
		add(L.QTY, (r[6] > 0 and ns.comma(r[6]) or format(L.LISTINGS, r[7])) .. (r[7] < 5 and " · " .. L.FEW or ""))
		if self.seen then
			local down, average = self.seen(slot)
			if down then add(L.SEEN, "|cfff0616d" .. ns.comma(down) .. "|r @ " .. ns.num(average)) end
		end
	end
	return table.concat(out, "\n")
end

function Chart:hover()
	local cx = self:cursor()
	local slotW = self.w / self.count
	if self.dragX then
		local back = math.floor(self.dragBack + (cx - self.dragX) / slotW + 0.5)
		if back ~= self.back then
			self.back = back
			self:draw()
		end
	end
	if cx < 0 or cx >= self.w then return self:unhover() end
	local index = math.floor(cx / slotW)
	local slot = self:lastSlot() - self.back - self.count + 1 + index
	if slot == self.hoverSlot then return end
	self.hoverSlot = slot
	local at = (index + 0.5) * slotW
	self.cross:ClearAllPoints()
	self.cross:SetPoint("BOTTOMLEFT", at, BOTTOM)
	self.cross:SetSize(1, self.h)
	self.cross:Show()
	local r = (self:rows() or {})[slot]
	self.pin:SetShown(r ~= nil and self.y ~= nil)
	if r and self.y then
		self.pin:ClearAllPoints()
		self.pin:SetPoint("CENTER", self.frame, "BOTTOMLEFT", at, self.y(self.mode == "day" and r[4] or Core.main(r)))
	end
	self.tip.text:SetText(self:describe(slot))
	self.tip:SetSize(self.tip.text:GetStringWidth() + 16, self.tip.text:GetStringHeight() + 14)
	self.tip:ClearAllPoints()
	if cx < self.w / 2 then
		self.tip:SetPoint("TOPLEFT", self.frame, "TOPLEFT", cx + 12, -2)
	else
		self.tip:SetPoint("TOPRIGHT", self.frame, "TOPLEFT", cx - 12, -2)
	end
	self.tip:Show()
end
