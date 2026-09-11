# -*- coding: utf-8 -*-
"""型号键的回归测试。

守的是三条性质，每条都对应一次真实的错误输出：
  1. 中西文口径要能归一（不然电脑/平板一个对照都没有）
  2. 变体词不许撞键（不然 Olive 3 会匹到 Olive 3 Max，价差彻底错）
  3. 配置串不许当型号号码（不然同一个 Laurel 3 被拆成三个键）
"""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONUTF8", "1")

from app.matching.modelkey import SERIES, model_keys, same_model  # noqa: E402

FAIL, PASS = [], [0]


def ok(cond, msg):
    if cond:
        PASS[0] += 1
    else:
        FAIL.append(msg)


# ─────────────── 1. 中西文口径归一（全部取自真实数据）───────────────
# 这些是实测中"永远匹配不上"的原样，差在：「吋」是中文单位、
# K 16 与 K16 空格不同、"2024 12th Gen Core" 商城根本不写。
REAL_PAIRS = [
    ("Rook K 16 16吋 2024 12th Gen Core",
     'ACME Laptop Rook K16 16" FHD | Intel Core i5-13420H | 16GB RAM | 512GB SSD'),
    ("ACME Cedar 2 11吋 2023",
     "ACME Tablet Acme Cedar 2 256GB 8GB RAM Space Gray + Pen + Mouse"),
    ("ACME Spruce 3 13英寸 2023",
     'ACME Tablet Acme Spruce 3 13" 512GB 12GB RAM Gold + Teclado + Lapiz'),
    ("ACME Cedar 4 12-inch",
     "ACME Tablet Acme Cedar 4 256GB 12 GB RAM White"),
]
for mine, store in REAL_PAIRS:
    ok(same_model(mine, store),
       f"中西文应归一：{mine[:38]} ≠ {store[:44]}")

# 空格不敏感 —— 最初那个病
ok(same_model("Rook K 16", "Rook K16"),
   "★ 'K 16' 与 'K16' 必须同键：我方登记写空格、商城写连写，"
   "这正是电脑品类 0 匹配的直接原因")

# 中文单位不该影响
ok(same_model("ACME Cedar 2 11吋", "ACME Cedar 2 11英寸"),
   "吋 / 英寸 / 寸 都只是单位，不该改变型号身份")


# ─────────────── 2. 变体词必须区分（撞键 = 错误价差）───────────────
# 第一版把这三个全归成 olive-3，价位差一大截，算出的价差是彻底错的且不报错。
VARIANT_MUST_DIFFER = [
    ("Olive 3", "Olive 3 Plus"),
    ("Olive 3 Plus", "Olive 3 Max"),
    ("Olive 3", "Olive 3 Max"),
    ("Laurel 2", "Laurel 2 Plus"),
    ("Laurel 3", "Laurel 3 Plus"),
    ("Juniper Watch 1", "Juniper Watch 1 Plus"),
    ("Cedar 2", "Cedar 3"),
    ("Spruce 2", "Spruce 3"),
]
for a, b in VARIANT_MUST_DIFFER:
    ok(not same_model(a, b),
       f"★ 变体必须区分：{a} 与 {b} 撞键会把不同价位的机型判成同款，"
       f"算出的价差完全错误且不报错")


# ─────────────── 3. 配置串不许当型号号码 ───────────────
# 商城标题里 512GB / 12GB / 50MP 若被当成型号号码，
# 同一个 Laurel 3 会被拆成 laurel-3 / laurel-3-512gb / laurel-3-512gb-12gb，
# 三个键互不相认 ⇒ 匹配不上。
CONFIG_NOISE = [
    ("Laurel 3", "ACME Laurel 3 512GB 12GB RAM"),
    ("Laurel 3", "ACME Laurel 3 256GB"),
    ("Olive 4", "ACME Olive 4 256GB 12GB 50MP"),
]
for a, b in CONFIG_NOISE:
    ok(same_model(a, b),
       f"★ 配置串不该改变型号身份：{a} ≠ {b} —— "
       f"512GB 被当成型号号码会把同款拆成多个键")

# 颜色/赠品/促销词同理
ok(same_model("Cedar 2", "ACME Tablet Cedar 2 Violet + Pen + Teclado Nuevo"),
   "颜色与赠品不该改变型号身份")


# ─────────────── 4. 系列词的识别 ───────────────
# 取标题里**最早出现**的系列词；同一起点上若有前缀重叠，长的必须排在前面。
ok(len(SERIES) == len(set(SERIES)), "SERIES 不许有重复项")
for k in model_keys("ACME Cedar 2"):
    ok(k.startswith("cedar"), f"Cedar 2 应识别为 cedar 系列，实得 {k}")
for k in model_keys("ACME Willow Buds 3 + funda Cedar"):
    ok(k.startswith("willow"), f"应取最早出现的系列词 willow，实得 {k}")


# ─────────────── 5. 边界安全 ───────────────
ok(model_keys(None) == set(), "None 不该炸")
ok(model_keys("") == set(), "空串不该炸")
ok(model_keys("完全不相关的东西") == set(), "认不出系列时应返回空集而不是瞎猜")
ok(not same_model("Olive 3", None), "有一边为空时不该判为同款")
ok(not same_model("随便什么", "另一个随便什么"),
   "★ 两边都认不出系列时**不能**判为同款 —— "
   "空集与空集相等会把所有无法识别的东西判成同一款")


# ─────────────── 6. 真实数据上的整体命中率不许退化 ───────────────
# 实测基线：114 个我方型号里 75 个能在商城找到（66%），
# 理论上限 82 个（72%）—— 其余 32 个是拉美商城确实没铺的代际。
try:
    from app import db
    my = [r["marketing_name"] for r in db.q(
        "SELECT marketing_name FROM my_product WHERE marketing_name IS NOT NULL")]
    titles = [r["title"] for r in db.q(
        """SELECT DISTINCT po.title FROM price_obs po JOIN brand b ON b.id=po.brand_id
           WHERE b.is_ours=1 AND po.product_kind='device'
             AND po.sale_price IS NOT NULL""")]
    if my and titles:
        store = set()
        for t in titles:
            store |= model_keys(t)
        hit = sum(1 for n in my if model_keys(n) & store)
        rate = hit / len(my)
        ok(rate >= 0.60,
           f"★ 命中率不该退化到 60% 以下（基线 66%，上限 72%），实得 {rate*100:.0f}%")
        # 平板与电脑曾经是 0，绝不能退回去
        for cat, floor in (("tablet", 0.8), ("pc", 0.2)):
            names = [r["marketing_name"] for r in db.q(
                "SELECT marketing_name FROM my_product WHERE category_code=?", (cat,))]
            if names:
                h = sum(1 for n in names if model_keys(n) & store)
                ok(h / len(names) >= floor,
                   f"★ {cat} 命中率不该低于 {floor*100:.0f}%（曾经是 0），"
                   f"实得 {h}/{len(names)}")
except Exception as e:                       # noqa: BLE001
    print(f"  （跳过真实数据检查：{type(e).__name__}）")




# ─────────── 渠道内部货号绝不能当型号名（2026-08-28 用户点名） ───────────
# 用户看到巴西穿戴表里全是 "MRPBAB0024PTO_PRD" 这类看不出机型的名字。
# 根因：cleaner._authoritative_sku 无条件信任 price_obs.sku_code，
# 而 Fast Shop（VTEX）把渠道内部商品号写进了这个字段 ⇒
# 503 个巴西产品里 492 个（98%）的型号名变成了货号，
# 「iPhone 17 Apple (256GB)」显示成「AEMG6L4BRAAZL_PRD」。
# 这是同一病根**第二次发作**（第一次是 Alkosto 把 EAN 条形码写进 sku_code），
# 说明"拒绝已知坏形态"是打地鼠 —— 必须改成权威表白名单。
from app.agents.cleaner import _authoritative_sku   # noqa: E402

for junk_code in ("221064_Fastshopbr", "AEMG6L4BRAAZL_PRD", "195949776212",
                  "10000000000000002", "JBLT530BTPTO_PRD"):
    ok(_authoritative_sku(junk_code) == "",
       f"★ 渠道内部货号不能当型号名：{junk_code}")
for real in ("Apple iPad Air 11 M3", "Samsung Galaxy Tab S10 Lite"):
    ok(_authoritative_sku(real) == real,
       f"权威 SKU_Short 值必须照常认：{real}")

_cl = (ROOT / "app/agents/cleaner.py").read_text(encoding="utf-8")
ok("_sku_whitelist" in _cl and "skumap" in _cl,
   "★ 必须用权威表**白名单**判定，不能再靠拒绝已知坏形态（打地鼠）")

# 配置要能解析出来：同一机型不同存储是不同价位段
from app.scraping.extract import parse_ram_rom      # noqa: E402

ok(parse_ram_rom("Motorola Edge 70 Fusion Plus512GB 5G")[1] == 512,
   "★ 容量紧贴词尾（Plus512GB）也要解析出来 —— \b 边界不成立会整条漏掉")
ok(parse_ram_rom("Xiaomi Redmi 15C 5G BR 8GB RAM 256GB") == (8, 256),
   "正常写法的 RAM/ROM 不能被改坏")

from app.agents.weekly import _label, _cfg_tag      # noqa: E402

ok(_label("Xiaomi", "Xiaomi 17 Xiaomi") == "Xiaomi 17",
   "★ 型号里重复出现的品牌词要去掉（实测 66 个 'Xiaomi Xiaomi 17 Xiaomi' 形态）")
ok(_cfg_tag({"rom_gb": 256, "ram_gb": 8}) == " 8+256GB", "配置尾巴：内存+存储")
ok(_cfg_tag({"rom_gb": 1024}) == " 1TB", "1024GB 要写成 1TB")
ok(_cfg_tag({"rom_gb": None}) == "", "解析不出配置就留空，不猜")

print(f"modelkey: {PASS[0]} 通过, {len(FAIL)} 失败")
for f in FAIL:
    print("  ✗", f)
sys.exit(1 if FAIL else 0)
