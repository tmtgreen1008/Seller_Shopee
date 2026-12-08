"""Phân hệ 2: chuẩn hóa tên, sinh mô tả, gợi ý từ khóa, kiểm tra từ cấm (rule-based)."""
import re
import unicodedata

TITLE_MAX = 120
STOPWORDS = {"và", "cho", "của", "với", "các", "một", "những", "là", "có", "để", "the", "a", "of", "and"}

# Di động 0[3,5,7,8,9]xxxxxxxx, cố định 02xxxxxxxxx; đầu +84/84 thay cho số 0.
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[35789]\d{8}|2\d{9})(?!\d)")
# Dấu cách, chấm, gạch giữa các chữ số ("0912 345 678", "0912.345.678") bị bỏ trước khi dò số điện thoại
DIGIT_SEP_RE = re.compile(r"(?<=\d)[\s.\-]+(?=\d)")
URL_RE = re.compile(r"(https?://|www\.)\S+|\b[\w-]+\.(com|vn|net|org|info|me|ly|shop|store|io|xyz|link)\b(/\S*)?", re.I)


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s or "").strip()


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", _norm(s))


def build_title(p: dict) -> dict:
    """Công thức: Thương hiệu + Loại sản phẩm + Đặc điểm nổi bật + Chất liệu/Quy cách + Đối tượng/Công dụng."""
    parts = [p.get("brand"), p.get("product_type"), p.get("feature"),
             p.get("material"), p.get("spec"), p.get("audience")]
    words, seen = [], set()
    for part in parts:
        part = _clean(part or "")
        if part and part.lower() not in seen:
            seen.add(part.lower())
            words.append(part)
    title = " ".join(words)
    truncated = len(title) > TITLE_MAX
    if truncated:
        # Ký tự thứ 121 là dấu cách thì 120 ký tự đầu đã kết thúc trọn một từ; ngược lại bỏ từ bị cắt dở
        title = title[:TITLE_MAX] if title[TITLE_MAX] == " " else title[:TITLE_MAX].rsplit(" ", 1)[0]
        title = title.rstrip()
    return {"title": title, "length": len(title), "truncated": truncated}


def build_description(p: dict, title: str) -> str:
    def bullets(text):
        return [f"- {_clean(x)}" for x in re.split(r"[\n;]", text or "") if _clean(x)]

    lines = [f"{title.upper()}", ""]
    if p.get("brand"):
        lines.append(f"Thương hiệu: {_clean(p['brand'])}")
    for label, key in [("Chất liệu", "material"), ("Quy cách / Kích thước", "spec"), ("Xuất xứ", "origin")]:
        if p.get(key):
            lines.append(f"{label}: {_clean(p[key])}")
    if p.get("selling_points"):
        lines += ["", "ĐIỂM NỔI BẬT"] + bullets(p["selling_points"])
    if p.get("usage"):
        lines += ["", "HƯỚNG DẪN SỬ DỤNG"] + bullets(p["usage"])
    lines += ["", "CHÍNH SÁCH ĐỔI TRẢ",
              "- Hỗ trợ đổi trả theo chính sách của Shopee khi sản phẩm lỗi hoặc không đúng mô tả.",
              "- Vui lòng quay video khi mở hàng để được hỗ trợ nhanh nhất.",
              "", "Cảm ơn bạn đã ghé shop!"]
    return "\n".join(lines)


def suggest_keywords(p: dict, title: str, limit: int = 15) -> list[str]:
    tokens = [t for t in re.findall(r"\w+", title.lower()) if t not in STOPWORDS and len(t) > 1]
    cands = []
    ptype = _clean(p.get("product_type") or "").lower()
    # cụm từ ghép: loại SP + từng thuộc tính; cụm 2-3 từ liên tiếp trong tên
    for key in ("feature", "material", "audience", "brand", "spec"):
        v = _clean(p.get(key) or "").lower()
        if v and ptype:
            cands.append(f"{ptype} {v}")
        if v:
            cands.append(v)
    for n in (3, 2):
        cands += [" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]
    if ptype:
        cands += [ptype, f"{ptype} giá rẻ", f"{ptype} chính hãng"]
    out, seen = [], set()
    for c in cands:
        c = _clean(c)
        if c and c not in seen and len(c) > 2:
            seen.add(c)
            out.append(c)
    return out[:limit]


def compliance_check(text: str, banned: list[dict]) -> list[dict]:
    """banned: [{keyword, severity, reason}]. Trả về các vi phạm tìm thấy."""
    t = _clean(text).lower()
    issues = []
    for b in banned:
        kw = _clean(b["keyword"]).lower()
        if kw and re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", t):
            issues.append({"keyword": b["keyword"], "severity": b["severity"], "reason": b["reason"]})
    if PHONE_RE.search(DIGIT_SEP_RE.sub("", t)):
        issues.append({"keyword": "số điện thoại", "severity": "high",
                       "reason": "Không để thông tin liên hệ ngoài sàn trong tên/mô tả"})
    if URL_RE.search(t):
        issues.append({"keyword": "đường link / website", "severity": "high",
                       "reason": "Không dẫn khách ra ngoài sàn"})
    return issues


def optimize(p: dict, banned: list[dict]) -> dict:
    t = build_title(p)
    desc = build_description(p, t["title"])
    return {
        "title": t, "description": desc,
        "keywords": suggest_keywords(p, t["title"]),
        "issues": compliance_check(t["title"] + "\n" + desc, banned),
    }
