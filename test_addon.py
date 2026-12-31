"""애드온을 게임 밖의 모의 경매장에서 돌린다. 실행: py -X utf8 test_addon.py [그림.png]"""
import sys
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import collect
import export_addon as ex

ADDON = HERE / "addon" / "PriceTape"
NOW = 1798305186 + 600
GAME = r'''
CLOCK=0; date=function(f,t) return os.date(f, t or time()) end; format=string.format
time=function() return EPOCH+math.floor(CLOCK) end; GetTime=function() return 1000+CLOCK end
strtrim=function(s) return (s:gsub("^%s+",""):gsub("%s+$","")) end
GetLocale=function() return "koKR" end
CX=0; GetCursorPosition=function() return CX,0 end
WIDGETS={}
local M={}
local function new(kind,parent)
  local w=setmetatable({kind=kind,parent=parent,shown=true,scripts={},pts={},w=0,h=0},{__index=function(t,k) return M[k] or (k:match("^[A-Z]") and function() end or nil) end})
  WIDGETS[#WIDGETS+1]=w; return w end
function M:SetScript(n,f) self.scripts[n]=f end
function M:Show() self.shown=true end
function M:Hide() self.shown=false end
function M:SetShown(v) self.shown=v and true or false end
function M:IsShown() return self.shown end
function M:SetSize(w,h) self.w,self.h=w,h end
function M:SetWidth(w) assert(w==w and w>=0 and w<5000,"bad width "..tostring(w)); self.w=w end
function M:SetAllPoints() self.all=true end
function M:GetScript(n) return self.scripts[n] end
function M:HasFocus() return false end
function M:SetFont(f,s) self.size=s end
function M:SetAlpha(a) self.alpha=a end
function M:GetFont() return "font.ttf",12 end
function M:SetTexture(v) self.file=v end
function M:SetVertexColor(r,g,b) assert(r and g and b); self.color={r,g,b,1} end
function M:SetGradient(o,a,b) self.grad={a,b} end
function M:SetHeight(h) self.h=h end
function M:GetWidth() return self.w end
function M:SetText(v) assert(v~=nil,"nil text"); self.text=tostring(v) end
function M:GetText() return self.text or "" end
function M:SetFrameLevel(n) self.level=n end
function M:GetFrameLevel() return self.level or 1 end
function M:GetEffectiveScale() return 1 end
function M:GetLeft() return self.left or 0 end
function M:GetTop() return self.top or 700 end
function M:GetRight() return self.right end
function M:GetStringWidth() return 130 end
function M:GetStringHeight() return 100 end
function M:ClearAllPoints() self.pts={} end
function M:SetPoint(p,a,b,c,d)
  if type(a)=="table" then self.pts={p,a,b,c or 0,d or 0} else self.pts={p,self.parent,p,a or 0,b or 0} end end
function M:SetStartPoint(p,r,x,y) self.s={x,y} end
function M:SetEndPoint(p,r,x,y) self.e={x,y} end
function M:SetThickness(v) self.thick=v end
function M:SetColorTexture(r,g,b,a) assert(r and g and b); self.color={r,g,b,a or 1} end
function M:SetTextColor(r,g,b) self.tcolor={r,g,b} end
function M:SetJustifyH(j) self.justify=j end
function M:SetEnabled(v) self.enabled=v end
function M:CreateTexture(_,layer,_,sub) local w=new("tex",self) w.layer=layer w.sub=sub or 0 return w end
function M:CreateLine(_,layer,_,sub) local w=new("line",self) w.layer=layer w.sub=sub or 0 return w end
function M:CreateFontString(_,layer) local w=new("font",self); w.layer=layer w.sub=9 return w end
function M:RegisterEvent(e) EV=self end
CreateFrame=function(kind,name,parent) local w=new(kind,parent); if name then _G[name]=w end return w end
UIParent=new("ui"); UIParent.w,UIParent.h=1600,900
SlashCmdList={}; TICK={}
GameFontNormal=new("fontobject"); CreateColor=function(r,g,b,a) return {r,g,b,a} end
TIP={}; GameTooltip={SetOwner=function() TIP={} end,AddLine=function(_,s) assert(s) TIP[#TIP+1]=s end,AddDoubleLine=function(_,a,b) assert(a and b) TIP[#TIP+1]=a.."="..b end,Show=function() end,Hide=function() end}
function hover(w) w.scripts.OnEnter(w) return table.concat(TIP,"\n") end
function mine(s) PriceTapeFrame.input.text=s PriceTapeFrame.input.scripts.OnEnterPressed(PriceTapeFrame.input) end
function columns() local d,u=0,0 for _,c in ipairs(PriceTapeFrame.columns) do d=d+(c.down.alpha or 0) u=u+(c.up.alpha or 0) end return d,u end
C_Timer={After=function(_,f) f() end, NewTicker=function(s,f) TICK[#TICK+1]={s,f,s} end}
hooksecurefunc=function(t,n,f) local o=t[n]; t[n]=function(...) local r=o(...) f(...) return r end end
GetCursorInfo=function() return CUR,CURID end; ClearCursor=function() CUR=nil end
C_Item={GetItemInfo=function(i) return "꿈풀"..i,nil,1,1,1,"","",20,"",1,VENDOR end}
VENDOR=100
SECRET={}; issecretvalue=function(v) return v==SECRET end
BOOK={}; FULL=true; READY=true; SENT={}
C_AddOns={LoadAddOn=function(n) return pyload(n) end}
local function noop() end
C_AuctionHouse={MakeItemKey=function(i) return {itemID=i,itemSuffix=0} end,
 SendSearchQuery=function(k) SENT[#SENT+1]=k.itemID end, SendSellSearchQuery=noop, StartCommoditiesPurchase=noop, CancelCommoditiesPurchase=noop,
 PostCommodity=noop, IsThrottledMessageSystemReady=function() return READY end,
 HasFullCommoditySearchResults=function() return FULL end, HasFullItemSearchResults=function() return FULL end,
 GetNumCommoditySearchResults=function(id) return GEAR and 0 or #BOOK end, GetNumItemSearchResults=function() return GEAR and #GEAR or 0 end,
 GetItemSearchResultInfo=function(k,i) return GEAR[i] end,
 GetCommoditySearchResultInfo=function(id,i) return {unitPrice=BOOK[i][1],quantity=BOOK[i][2],numOwnerItems=BOOK[i][3] or 0} end}
function fire(e,...) EV.scripts.OnEvent(EV,e,...) end
function step(sec) for i=1,sec*2 do CLOCK=CLOCK+0.5 for _,t in ipairs(TICK) do t[3]=t[3]-0.5 if t[3]<=0 then t[3]=t[1] t[2]() end end end end
function select_item(id) C_AuctionHouse.SendSearchQuery({itemID=id,itemSuffix=0},{}) step(1) end
function book(...) BOOK={...} fire("COMMODITY_SEARCH_RESULTS_UPDATED",ID or 13463) end
'''


def stats(p10, qty=6000):
    return [p10 - 50, p10, int(p10 * 1.25), int(p10 * 1.7), p10 * 2, qty, 200]


TODAY = (NOW + ex.KST) // 86400
SOLD = {"13463": {TODAY - 6 + i: v * 100 for i, v in enumerate((2920, 2223, 2040, 1692, 2002, 1591, 2389))},
        "7": {TODAY: 0, TODAY - 1: 60}}


def snapshots():
    import random
    rnd, p, out = random.Random(3), 3700, []
    for h in range(29 * 24, -1, -1):
        p = max(2600, min(4400, p + rnd.randint(-110, 110)))
        items = {"13463": stats(p, rnd.randint(3000, 7000)), "7:1": stats(500, 3), "7:2": stats(700, 2)}
        if h not in (5, 6):
            out.append((NOW - 600 - h * 3600, lambda items=items: items))
    return out


class Game:
    def __init__(self, data=True):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().EPOCH = NOW
        self.lua.execute(GAME)
        text = ex.render(ex.build(snapshots(), {}, SOLD), NOW + 60) if data else None

        def load(name):
            if not text:
                return False, "MISSING"
            self.lua.execute(text)
            return True, None
        self.lua.globals().pyload = load
        ns = self.lua.table()
        self.ns = ns
        for f in ("Locale", "Core", "Style", "Chart", "Main"):
            chunk = self.lua.eval("function(s,n,ns) return assert(loadstring(s,n))('PriceTape',ns) end")
            chunk((ADDON / f"{f}.lua").read_text(encoding="utf-8"), f, ns)
        self('fire("PLAYER_LOGIN") fire("AUCTION_HOUSE_SHOW")')

    def __call__(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def text(self, path):
        return self.ev(f"PriceTapeFrame.{path}.text")


class Core(unittest.TestCase):
    def setUp(self):
        self.g = Game()
        self.g.lua.globals().Core = self.g.ns["Core"]

    def test_percentiles_match_collector(self):
        rows = [(10, 10), (20, 40), (30, 40), (40, 10), (999, 1)]
        want = collect.summarize([{"item": {"id": 1}, "quantity": q, "unit_price": p} for p, q in rows])["1"]
        got = list(self.g.ev("(Core.stats({%s}))" % ",".join(f"[{p}]={q}" for p, q in rows)).values())
        self.assertEqual(got, want[:6])

    def test_profit_line_uses_confirmed_deposit(self):
        self.assertAlmostEqual(self.g.ev("Core.deposit(100,8)*3"), 60)
        self.assertEqual(self.g.ev("Core.maxBuy(3700,100,8)"), 3495)
        self.assertEqual(self.g.ev("Core.maxBuy(3700,100,2)"), 3510)

    def test_certain_cancels_are_not_counted(self):
        def changes(before, after, own="{}", gear="nil"):
            snap = "{book=%s,own=%s,full=true,gear=%s}"
            out = self.g.ev(f"Core.compare({snap % (before, own, gear)},{snap % (after, own, gear)})")
            return sorted(tuple(c.values()) for c in out.values())
        for name, args, want in (
                ("더 싼 게 그대로", ("{[36]=100,[37]=50}", "{[36]=100,[37]=20}"), []),
                ("싼 쪽은 줄었지만 남음", ("{[36]=100,[37]=50}", "{[36]=60,[37]=20}"), [(36, -40)]),
                ("싼 쪽이 다 빠짐", ("{[36]=100,[37]=50}", "{[37]=20}"), [(36, -100), (37, -30)]),
                ("싼 매물이 그사이 올라옴", ("{[37]=50}", "{[36]=100,[37]=20}"), [(36, 100), (37, -30)]),
                ("위쪽에 올라온 것은 셈", ("{[36]=100,[37]=50}", "{[36]=100,[37]=90}"), [(37, 40)]),
                ("싼 게 내 것뿐", ("{[36]=20,[37]=50}", "{[36]=20,[37]=20}", "{[36]=20}"), [(37, -30)]),
                ("장비", ("{[36]=1,[37]=3}", "{[36]=1,[37]=1}", "{}", "true"), [(37, -2)])):
            self.assertEqual(changes(*args), want, name)

    def test_price_input(self):
        for s, want in (("37.5", 3750), (" 1,200 ", 120000), ("5골", 50000), ("0", None), ("abc", None), ("", None), ("37실버", 3700)):
            self.assertEqual(self.g.ev(f'Core.parsePrice("{s}")'), want, s)

    def test_decode_round_trip(self):
        d = self.g.ev("Core.decode(PriceTapeData,13463)")
        self.assertEqual(len(list(d["days"])), 30)
        self.assertEqual(len(list(d["hours"])), 166)
        self.assertTrue(self.g.ev("Core.decode(PriceTapeData,7).mixed"))
        self.assertIsNone(self.g.ev("Core.decode(PriceTapeData,999)"))


class Window(unittest.TestCase):
    def test_book_flow_and_queue(self):
        g = Game()
        g("select_item(13463) book({3600,100},{3700,50,20},{3800,500})")
        self.assertEqual((g.text("rows[1].price"), g.text("rows[2].qty")), ("36.00", "50"))
        self.assertTrue(g.ev("PriceTapeFrame.rows[2].mine.shown and PriceTapeFrame.rows[2].here.shown"))
        self.assertFalse(g.ev("PriceTapeFrame.rows[1].mine.shown"))
        self.assertIn("내 것|r=20", g.ev("hover(PriceTapeFrame.rows[2])"))
        self.assertIn("누적=650", g.ev("hover(PriceTapeFrame.rows[3])"))
        self.assertEqual((g.text("ahead"), g.text("eta"), g.text("hint")), ("130", "재는 중", "37.00"))
        g("for i=1,40 do step(5) book({3600,100-i},{3700,50,20},{3800,500}) end")
        self.assertEqual((g.text("downText"), g.text("upText"), g.text("ahead")), ("40", "0", "90"))
        self.assertTrue(g.ev("PriceTapeFrame.rows[1].gone.shown"))
        self.assertRegex(g.text("eta"), "분$")
        self.assertEqual(g.ev("(columns())"), 10)
        self.assertEqual(g.ev("(function() local s=0 for _,m in pairs(PriceTapeDB.flow[13463]) do s=s+m[1] end return s end)()"), 40)

    def test_cancels_do_not_shorten_the_wait(self):
        g = Game()
        g('select_item(13463) book({3600,1000},{3700,1000}) mine("38") for i=1,40 do step(5) book({3600,1000},{3700,1000-i*10}) end')
        self.assertEqual((g.text("downText"), g.text("ahead"), g.text("eta")), ("0", "1,600", "▼ 밀림"))
        self.assertIsNone(g.ev("PriceTapeDB.flow[13463]"))

    def test_bars_fit_and_segments_add_up(self):
        g = Game()
        g("select_item(13463) book({3600,900},{3700,5}) step(5) book({3600,20},{3700,400},{3750,1}) step(5) book({3600,30,10},{3700,3000},{3750,1})")
        for i in (1, 2, 3):
            total = g.ev(f"(function() local s=0 for _,k in ipairs({{'mine','base','added','gone'}}) do local t=PriceTapeFrame.rows[{i}][k] if t.shown then s=s+t.w+2 end end return s end)()")
            self.assertLessEqual(total, 286 + 8)

    def test_profit_line(self):
        g = Game()
        g('select_item(13463) book({1000,5},{3600,100},{3700,900}) mine("37")')
        self.assertEqual(g.text("buy"), "≤ 34.95")
        self.assertEqual([g.ev(f"PriceTapeFrame.rows[{i}].cheap.shown") for i in (1, 2, 3)], [True, False, False])
        self.assertTrue(g.ev("PriceTapeFrame.rows[3].here.shown"))

    def test_click_a_row_to_set_and_clear_my_price(self):
        g = Game()
        g('select_item(13463) book({3600,100},{3700,900}) R=PriceTapeFrame.rows[2] R.scripts.OnClick(R,"LeftButton")')
        self.assertEqual((g.ev("PriceTapeDB.mine[13463]"), g.text("input"), g.text("ahead")), (3700, "37.00", "1,000"))
        g('R.scripts.OnClick(R,"RightButton")')
        self.assertEqual((g.ev("PriceTapeDB.mine[13463]"), g.text("input"), g.text("ahead")), (None, "", ""))

    def test_gold_items_use_gold_everywhere(self):
        g = Game()
        g('ID=999 select_item(999) book({59900,3},{65000,2}) mine("6.4")')
        self.assertEqual((g.text("rows[1].price"), g.ev("PriceTapeDB.mine[999]"), g.text("input")), ("5.99", 64000, "6.40"))
        self.assertIn("Gold", g.text("hero"))
        g("ID=nil select_item(13463) book({3600,100})")
        self.assertIn("Silver", g.text("hero"))

    def test_partial_list_is_not_counted_as_gone(self):
        g = Game()
        g("select_item(13463) book({3600,100},{3700,50}) step(5) FULL=false book({3600,100})")
        self.assertEqual(g.text("downText"), "0")

    def test_gap_and_empty_do_not_create_flow(self):
        g = Game()
        g("select_item(13463) book({3600,100}) READY=false step(70) book({3600,10})")
        self.assertEqual(g.text("downText"), "0")
        g("book()")
        self.assertEqual((g.text("empty"), g.ev("PriceTapeFrame.rows[1].shown")), ("매물 없음", False))
        g("step(5) book({3600,100})")
        self.assertEqual((g.text("upText"), g.text("empty")), ("0", ""))

    def test_no_query_while_user_buys_or_posts(self):
        g = Game()
        g("select_item(13463) book({3600,100}) step(10) C_AuctionHouse.StartCommoditiesPurchase() N=#SENT step(15)")
        self.assertEqual(g.ev("#SENT-N"), 0)
        self.assertEqual(g.ev("hover(PriceTapeFrame.live.parent)"), "거래 중이라 잠시 멈춤")
        g('fire("COMMODITY_PURCHASE_SUCCEEDED") step(8)')
        self.assertGreater(g.ev("#SENT-N"), 0)
        g("book({3600,90}) C_AuctionHouse.PostCommodity() N=#SENT step(2)")
        self.assertEqual(g.ev("#SENT-N"), 0)

    def test_scan_by_another_addon_does_not_steal_the_item(self):
        g = Game()
        g("select_item(13463) book({3600,100}) for i=1,30 do C_AuctionHouse.SendSearchQuery({itemID=i,itemSuffix=0},{}) step(0.5) if i<30 then assert(PriceTapeFrame.title.text=='꿈풀13463') end end")

    def test_poll_every_five_seconds_only_when_open(self):
        g = Game()
        g("select_item(13463) step(5) N=#SENT for i=1,12 do step(5) book({3600,100}) end")
        self.assertIn(g.ev("#SENT-N"), (11, 12, 13))
        g('fire("AUCTION_HOUSE_CLOSED") N=#SENT step(60)')
        self.assertEqual(g.ev("#SENT-N"), 0)

    def test_secret_values_and_drop(self):
        g = Game()
        g("select_item(13463) book({SECRET,1})")
        self.assertEqual(g.text("empty"), "게임이 값을 숨김")
        g('CUR="item" CURID=7 PriceTapeFrame.scripts.OnReceiveDrag()')
        self.assertEqual((g.text("title"), g.text("tag")), ("꿈풀7", "옵션 섞임 · 최저가"))

    def test_gear_listings(self):
        g = Game()
        g("GEAR={{buyoutAmount=5000,quantity=1},{bidAmount=5,quantity=1},{buyoutAmount=5000,quantity=1,containsOwnerItem=true}} select_item(7)")
        self.assertEqual(g.text("rows[1].qty"), "2")
        self.assertFalse(g.ev("PriceTapeFrame.rows[2].shown"))
        g("N=#SENT step(60)")
        self.assertEqual(g.ev("#SENT-N"), 0)

    def test_late_item_name(self):
        g = Game()
        g("REAL=C_Item.GetItemInfo C_Item.GetItemInfo=function() end select_item(13463) book({3600,100})")
        self.assertEqual((g.text("title"), g.text("buy")), ("13463", "-"))
        g("C_Item.GetItemInfo=REAL book({3600,100})")
        self.assertEqual(g.text("title"), "꿈풀13463")

    def test_works_without_data(self):
        g = Game(data=False)
        g("select_item(13463) book({3600,100}) for _,w in ipairs(WIDGETS) do if w.scripts.OnEnter and w.shown and (w.kind~='Button' or w.p or not w.parent.rows) then w.scripts.OnEnter(w) end end")
        self.assertEqual((g.text("rows[1].price"), g.text("age"), g.text("change")), ("36.00", "", ""))

    def test_every_tooltip_opens(self):
        g = Game()
        every = "for _,w in ipairs(WIDGETS) do if w.scripts.OnEnter and (not w.price or w.p) then w.scripts.OnEnter(w) if w.scripts.OnLeave then w.scripts.OnLeave(w) end end end"
        g(every)
        g("select_item(13463) book({3600,100},{3700,5,5}) step(5) book({3600,90},{3700,9,5})" + every)

    def test_next_slot_loads_after_data_gets_old(self):
        g = Game()
        g("select_item(13463) READY=false step(4000)")
        self.assertIn("자료 2번", g.ev("PriceTapeDB.log[#PriceTapeDB.log]"))

    def test_hours_without_quantity(self):
        g = Game()
        g.lua.globals().Core = g.ns["Core"]
        g("""local o=Core.decode Core.decode=function(...) local d=o(...) for _,r in pairs(d.hours) do r[3],r[4],r[5],r[6]=0,0,0,0 end for _,r in pairs(d.days) do r[5]=0 end return d end
        select_item(13463) for _,w in ipairs(WIDGETS) do if w.scripts.OnMouseWheel and w.scripts.OnEnter then C=w end end
        TIPS={} for _,d in ipairs({7,30}) do PriceTapeFrame.ranges[d].scripts.OnClick() CX=150 C.scripts.OnEnter() C.scripts.OnUpdate()
          for _,w in ipairs(WIDGETS) do if type(w.text)=="string" and (w.text:find("중앙") or w.text:find("최저") or w.text:find("시가")) then TIPS[d]=w.text end end end""")
        self.assertIn("200건", g.ev("TIPS[7]"))
        self.assertNotIn("매물", g.ev("TIPS[30]"))

    def test_chart_ranges_zoom_drag_hover(self):
        g = Game()
        g('''select_item(13463) book({3600,100},{3700,50})
        for _,w in ipairs(WIDGETS) do if w.scripts.OnMouseWheel and w.scripts.OnEnter then C=w end end
        for _,d in ipairs({1,7,30}) do PriceTapeFrame.ranges[d].scripts.OnClick() CX=150 C.scripts.OnEnter() C.scripts.OnUpdate()
          for i=1,12 do C.scripts.OnMouseWheel(C,1) end C.scripts.OnMouseDown(C,"LeftButton") CX=300 C.scripts.OnUpdate() C.scripts.OnMouseUp()
          for i=1,30 do C.scripts.OnMouseWheel(C,-1) end C.scripts.OnUpdate() CX=390 C.scripts.OnUpdate() CX=20 C.scripts.OnUpdate() end C.scripts.OnLeave()''')

    def test_no_estimate_without_my_price(self):
        g = Game()
        g("select_item(13463) for i=1,60 do step(5) book({3600,1000-i},{3700,50}) end")
        self.assertEqual((g.text("eta"), g.ev("PriceTapeFrame.marker.shown")), ("", False))
        g('mine("37")')
        self.assertEqual(g.text("ahead"), "990")
        self.assertRegex(g.text("eta"), "시간$|분$")

    def test_spike_does_not_flatten_the_chart(self):
        g = Game()
        g("select_item(13463)")
        chart = "for _,w in ipairs(WIDGETS) do if w.scripts.OnMouseWheel and w.scripts.OnEnter then C=w end end"
        g(chart + " LOW=function() local m=0 for _,w in ipairs(WIDGETS) do if w.parent==C and w.kind=='line' and w.shown and w.thick==2 then m=math.max(m,w.s[2]) end end return m end")
        before = g.ev("LOW()")
        g.lua.globals().Core = g.ns["Core"]
        g("""local o=Core.decode Core.decode=function(...) local d=o(...) for _,r in pairs(d.hours) do r[3]=r[3]*3 end return d end
        fire("AUCTION_HOUSE_SHOW")""")
        self.assertAlmostEqual(g.ev("LOW()"), before)

    def test_daily_sales(self):
        g = Game()
        g("select_item(13463)")
        self.assertEqual(g.text("sold"), "~2,122")
        self.assertEqual([round(g.ev(f"PriceTapeFrame.sales[{i}].h"), 1) for i in (1, 6)], [18, round(1591 / 2920 * 18, 1)])
        tip = g.ev("hover(PriceTapeFrame.sales[1].parent)")
        self.assertIn("=2,389", tip)
        self.assertIn("최근 7일 평균", tip)
        g("ID=7 select_item(7)")
        self.assertEqual((g.text("sold"), g.ev("PriceTapeFrame.sales[5].shown")), ("~0.3", False))
        g("ID=999 select_item(999)")
        self.assertEqual((g.text("sold"), g.ev("PriceTapeFrame.sales[7].shown")), ("-", False))

    def test_flash_and_pulse(self):
        g = Game()
        g("select_item(13463) book({3600,100}) step(5) book({3600,60}) PriceTapeFrame.scripts.OnUpdate(PriceTapeFrame,0.02)")
        self.assertTrue(g.ev("PriceTapeFrame.rows[1].flash.shown"))
        g("step(2) PriceTapeFrame.scripts.OnUpdate(PriceTapeFrame,2)")
        self.assertFalse(g.ev("PriceTapeFrame.rows[1].flash.shown"))

    def test_collapse_stops_polling_but_keeps_price(self):
        g = Game()
        g('select_item(13463) book({3600,100}) PriceTapeFrame.fold.scripts.OnClick() N=#SENT step(20)')
        self.assertEqual((g.ev("#SENT-N"), g.ev("PriceTapeFrame.h")), (0, 50))
        self.assertIn("36.00", g.text("hero"))


def picture(path, days="7", hover=None):
    import re
    from PIL import Image, ImageDraw, ImageFont
    g = Game()
    g(f"""select_item(13463) PriceTapeFrame.ranges[{days}].scripts.OnClick()
    local r={{}} for i=0,29 do r[#r+1]={{3550+i*17,(i*137)%420+8,i==7 and 60 or 0}} end
    r[1]={{3190,14,0}}
    for k=1,130 do step(5) local a,b,c=(k*7919)%90,(k*104729)%70,(k*31)%40
      r[2][2]=math.max(9,r[2][2]+(k%3==0 and -a or k%4==0 and b or 0)) r[4][2]=math.max(20,r[4][2]+(k%5==0 and -b or k%7==0 and a or 0))
      if k%11==0 then r[6][2]=math.max(30,r[6][2]-c*2) end book(unpack(r)) end
    PriceTapeFrame.scripts.OnUpdate(PriceTapeFrame,0.1)""")
    if hover:
        g(f"for _,w in ipairs(WIDGETS) do if w.scripts.OnMouseWheel and w.scripts.OnEnter then CX={hover} w.scripts.OnEnter() w.scripts.OnUpdate() end end")
    F, Z = g.ev("PriceTapeFrame"), 2
    img = Image.new("RGB", (int(F.w) * Z, int(F.h) * Z))
    draw = ImageDraw.Draw(img, "RGBA")
    font = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", int((s or 12) * Z))
    same = g.lua.eval("rawequal")
    plain = lambda s: re.sub(r"\|c[0-9a-f]{8}|\|r", "", re.sub(r"\|T.*?\|t", "    ", s if isinstance(s, str) else ""))

    def box(w):                            # 왼쪽 위 기준 좌표
        if same(w, F):
            return 0, 0, F.w, F.h
        if w.all:
            return box(w.parent)
        if same(w, F.back):
            return 1, 1, F.w - 2, F.h - 2
        if w.parent.back and same(w, w.parent.back):
            x, y, bw, bh = box(w.parent)
            return x + 1, y + 1, bw - 2, bh - 2
        p, rel, rp, x, y = [w.pts[i] for i in range(1, 6)]
        rx, ry, rw, rh = box(rel)
        lines = plain(w.text).split("\n")
        width = w.w if w.w or w.kind != "font" else max(draw.textlength(s, font(w.size)) for s in lines) / Z
        height = w.h if w.kind != "font" else len(lines) * (w.size or 12) * 1.2
        ax = rx + (0 if "LEFT" in rp else rw if "RIGHT" in rp else rw / 2) + x
        ay = ry + (0 if "TOP" in rp else rh if "BOTTOM" in rp else rh / 2) - y
        return (ax - (0 if "LEFT" in p else width if "RIGHT" in p else width / 2),
                ay - (0 if "TOP" in p else height if "BOTTOM" in p else height / 2), width, height)

    def depth(w):
        n = w.parent.level or 0
        while w and not same(w, F):
            if not w.shown:
                return None
            n, w = n + 10, w.parent
        return n
    layers = ["BACKGROUND", "BORDER", "ARTWORK", "OVERLAY"]
    todo = []
    for n, w in enumerate(g.ev("WIDGETS").values()):
        if w.kind in ("tex", "line", "font") and (w.kind == "line" or w.all or len(list(w.pts)) or same(w, F.back)) and w.shown:
            d = depth(w)
            if d is not None:
                todo.append(((d, layers.index(w.layer or "ARTWORK"), w.sub or 0, n), w))
    rgb = lambda t: [int(max(0, min(1, v)) * 255) for v in list(t.values())]
    for _, w in sorted(todo, key=lambda e: e[0]):
        fade = 1 if w.alpha is None else w.alpha
        if w.kind == "line":
            x, y, _, h = box(w.parent)
            c = rgb(w.color)
            draw.line([(x + w.s[1]) * Z, (y + h - w.s[2]) * Z, (x + w.e[1]) * Z, (y + h - w.e[2]) * Z], tuple(c), int(w.thick * Z))
            continue
        x, y, bw, bh = box(w)
        if w.kind == "tex":
            if w.grad:
                a, b = rgb(w.grad[1]), rgb(w.grad[2])
                for s in range(int(bh)):
                    k = s / max(1, bh)
                    draw.rectangle([x * Z, (y + s) * Z, (x + bw) * Z - 1, (y + s + 1) * Z - 1], tuple(int(q + (p - q) * k) for p, q in zip(a, b)))
            elif w.color:
                c = rgb(w.color)
                c[3] = int(c[3] * fade)
                shape = draw.ellipse if w.file else draw.rectangle
                shape([x * Z, y * Z, (x + bw) * Z - 1, (y + bh) * Z - 1], tuple(c))
            elif w.file:
                draw.rectangle([x * Z, y * Z, (x + bw) * Z, (y + bh) * Z], (70, 110, 60))
        elif w.text:
            base = tuple(rgb(w.tcolor)) if w.tcolor else (255, 255, 255)
            for n, line in enumerate(w.text.split("\n")):
                length = draw.textlength(plain(line), font(w.size)) / Z
                if w.w and length > w.w:
                    print("잘림:", round(length), ">", w.w, plain(line))
                tx, color = x + (bw - length if w.justify == "RIGHT" and w.w else 0), base
                for part in re.split(r"(\|c[0-9a-f]{8}|\|r|\|T.*?\|t)", line):
                    if part.startswith("|c"):
                        color = tuple(int(part[i:i + 2], 16) for i in (4, 6, 8))
                    elif part == "|r":
                        color = base
                    elif part.startswith("|T"):
                        s = int(part.split(":")[1])
                        draw.ellipse([(tx + 3) * Z, (y + 3) * Z, (tx + 3 + s * .8) * Z, (y + 3 + s * .8) * Z], (190, 195, 205))
                    else:
                        draw.text((tx * Z, (y + n * (w.size or 12) * 1.2) * Z), part, color, font(w.size))
                        tx += draw.textlength(part, font(w.size)) / Z
    x, y, _, h = box(F.input)
    draw.text((x * Z, (y + 3) * Z), F.input.text or "", (242, 245, 250), font(14))
    img.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        picture(*sys.argv[1:])
    else:
        unittest.main()
