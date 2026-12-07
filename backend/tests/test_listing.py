import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app import listing

BANNED = [{"keyword": "tốt nhất", "severity": "medium", "reason": "so sánh tuyệt đối"},
          {"keyword": "zalo", "severity": "high", "reason": "ngoài sàn"}]


def test_title_formula_order_and_dedupe():
    t = listing.build_title({"brand": "Under Bro", "product_type": "Miếng rửa mặt",
                             "feature": "silicone mềm", "material": "Silicone", "audience": "Silicone"})
    assert t["title"] == "Under Bro Miếng rửa mặt silicone mềm Silicone"


def test_title_truncated_at_word_boundary():
    t = listing.build_title({"product_type": "áo " * 80})
    assert t["length"] <= listing.TITLE_MAX and t["truncated"]


def test_compliance_finds_keyword_phone_url():
    text = "Áo tốt nhất, liên hệ 0912345678 hoặc www.shop.vn"
    kws = {i["keyword"] for i in listing.compliance_check(text, BANNED)}
    assert {"tốt nhất", "số điện thoại", "đường link / website"} <= kws


def test_compliance_whole_word_only():
    assert listing.compliance_check("zalopay", BANNED) == []
    assert listing.compliance_check("kết nối Zalo", BANNED)[0]["keyword"] == "zalo"


def test_optimize_returns_keywords_and_clean_description():
    r = listing.optimize({"product_type": "Bình giữ nhiệt", "feature": "inox 304", "usage": "Rửa sạch;Tráng nước sôi"}, BANNED)
    assert r["keywords"] and "bình giữ nhiệt" in r["keywords"]
    assert "- Rửa sạch" in r["description"] and r["issues"] == []
