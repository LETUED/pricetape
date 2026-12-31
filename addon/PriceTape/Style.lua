local _, ns = ...

-- 가격은 호박색, 빠짐(사는 힘)은 빨강, 올라옴(파는 힘)은 파랑, 내 것과 이득은 초록. 화면 어디서나 같은 뜻으로 쓴다
ns.C = {
	surface = { 0.055, 0.063, 0.078 }, raised = { 0.105, 0.118, 0.145 }, edge = { 0.18, 0.20, 0.24 },
	ink = { 0.95, 0.96, 0.98 }, ink2 = { 0.66, 0.69, 0.75 }, ink3 = { 0.42, 0.45, 0.51 },
	price = { 0.80, 0.56, 0.10 }, down = { 0.90, 0.28, 0.30 }, up = { 0.24, 0.53, 0.96 }, mine = { 0.12, 0.66, 0.41 }, gain = { 0.30, 0.88, 0.56 },
	stock = { 0.30, 0.34, 0.41 }, warn = { 1.00, 0.60, 0.20 },
}
local C = ns.C
local CIRCLE = "Interface\\CHARACTERFRAME\\TempPortraitAlphaMask"

function ns.comma(n)
	local s, k = tostring(math.floor(n + 0.5)), 1
	while k > 0 do s, k = s:gsub("^(%d+)(%d%d%d)", "%1,%2") end
	return s
end

-- 아이템마다 실버나 골드 하나로 통일해 단위 글자를 없앤다. 단위는 동전 그림으로 한 번만 보여 준다
ns.div = 100
function ns.setUnit(copper)
	local div = copper >= 10000 and 10000 or 100
	local changed = div ~= ns.div
	ns.div = div
	return changed
end
function ns.num(copper)
	local v = copper / ns.div
	return v >= 1000 and ns.comma(v) or format("%.2f", v)
end
function ns.coin(size)
	return format("|TInterface\\MoneyFrame\\UI-%sIcon:%d:%d:2:0|t", ns.div == 100 and "Silver" or "Gold", size, size)
end

function ns.setFont(s, size)
	-- 사용자가 바꾼 글꼴을 그대로 따른다
	s:SetFont((GameFontNormal and GameFontNormal:GetFont()) or STANDARD_TEXT_FONT, size, "")
end

function ns.text(parent, size, color, point, x, y, width, justify)
	local s = parent:CreateFontString(nil, "OVERLAY")
	ns.setFont(s, size)
	s:SetTextColor(color[1], color[2], color[3])
	s:SetPoint(point, x, y)
	if width then
		s:SetWidth(width)
		s:SetWordWrap(false)
	end
	s:SetJustifyH(justify or "LEFT")
	return s
end

function ns.paint(t, color, alpha) t:SetColorTexture(color[1], color[2], color[3], alpha or 1) end

function ns.box(parent, layer, color, alpha)
	local t = parent:CreateTexture(nil, layer)
	ns.paint(t, color, alpha)
	return t
end

function ns.paintCircle(t, color) t:SetVertexColor(color[1], color[2], color[3]) end

function ns.circle(parent, layer, size, color)
	local t = parent:CreateTexture(nil, layer)
	t:SetTexture(CIRCLE)
	ns.paintCircle(t, color)
	t:SetSize(size, size)
	return t
end

-- fill(add): add(왼쪽, 오른쪽)로 줄을 넣는다
function ns.tip(frame, title, fill)
	frame:EnableMouse(true)
	frame:SetScript("OnEnter", function()
		GameTooltip:SetOwner(frame, "ANCHOR_RIGHT")
		GameTooltip:AddLine(type(title) == "function" and title() or title, 1, 1, 1)
		fill(function(left, right)
			if right then
				GameTooltip:AddDoubleLine(left, right, 0.66, 0.69, 0.75, 1, 1, 1)
			else
				GameTooltip:AddLine(left, 0.66, 0.69, 0.75, true)
			end
		end)
		GameTooltip:Show()
	end)
	frame:SetScript("OnLeave", function() GameTooltip:Hide() end)
end

function ns.button(parent, label, width, height, point, x, y, onClick)
	local b = CreateFrame("Button", nil, parent)
	b:SetSize(width, height)
	b:SetPoint(point, x, y)
	b.label = ns.text(b, 11, C.ink3, "CENTER", 0, 0)
	b.label:SetText(label)
	b.mark = ns.box(b, "ARTWORK", C.price)
	b.mark:SetPoint("BOTTOM", 0, 0)
	b.mark:SetSize(width - 10, 2)
	b.mark:Hide()
	function b:setActive(on)
		self.mark:SetShown(on)
		local c = on and C.ink or C.ink3
		self.label:SetTextColor(c[1], c[2], c[3])
	end
	b:SetScript("OnClick", onClick)
	return b
end
