"""Generate multilingual (EN/KN/HI) PDF crop reports with Indic font shaping."""

from pathlib import Path
from fpdf import FPDF

from app.models import Report

FONTS_DIR = Path(__file__).resolve().parent.parent / "fonts"

FONT_FILES = {
    "en": ("NotoSans", FONTS_DIR / "NotoSans-Regular.ttf"),
    "kn": ("NotoSansKannada", FONTS_DIR / "NotoSansKannada-Regular.ttf"),
    "hi": ("NotoSansDevanagari", FONTS_DIR / "NotoSansDevanagari-Regular.ttf"),
}

LABELS: dict[str, dict[str, str]] = {
    "en": {
        "heading": "AGRO NOVA - Crop Report",
        "demo": "Demo",
        "report_id": "Report",
        "field": "Field",
        "date": "Date",
        "status": "Status",
        "summary": "What was seen",
        "next_step": "Next step",
        "location": "Photo location (Demo)",
        "advice": "For treatment advice, always ask your local Agriculture Officer or Krishi Vigyan Kendra (KVK).",
        "status_good": "Good",
        "status_watch": "Watch",
        "status_act_now": "Act now",
    },
    "kn": {
        "heading": "AGRO NOVA - ಬೆಳೆ ವರದಿ",
        "demo": "ಡೆಮೋ",
        "report_id": "ವರದಿ",
        "field": "ಹೊಲ",
        "date": "ದಿನಾಂಕ",
        "status": "ಸ್ಥಿತಿ",
        "summary": "ಕಂಡುಬಂದ ಅಂಶ",
        "next_step": "ಮುಂದಿನ ಹಂತ",
        "location": "ಫೋಟೋ ಸ್ಥಳ (ಡೆಮೋ)",
        "advice": "ಚಿಕಿತ್ಸೆಯ ಸಲಹೆಗಾಗಿ ಯಾವಾಗಲೂ ನಿಮ್ಮ ಸ್ಥಳೀಯ ಕೃಷಿ ಅಧಿಕಾರಿ ಅಥವಾ ಕೃಷಿ ವಿಜ್ಞಾನ ಕೇಂದ್ರವನ್ನು (KVK) ಕೇಳಿ.",
        "status_good": "ಚೆನ್ನಾಗಿದೆ",
        "status_watch": "ಗಮನಿಸಿ",
        "status_act_now": "ತಕ್ಷಣ ಕ್ರಮ",
    },
    "hi": {
        "heading": "AGRO NOVA - फसल रिपोर्ट",
        "demo": "डेमो",
        "report_id": "रिपोर्ट",
        "field": "खेत",
        "date": "तारीख",
        "status": "स्थिति",
        "summary": "क्या दिखा",
        "next_step": "अगला कदम",
        "location": "फोटो स्थान (डेमो)",
        "advice": "उपचार की सलाह के लिए हमेशा अपने स्थानीय कृषि अधिकारी या कृषि विज्ञान केंद्र (KVK) से पूछें।",
        "status_good": "अच्छा",
        "status_watch": "ध्यान दें",
        "status_act_now": "तुरंत कदम",
    },
}


def render_report_pdf(report: Report, lang: str = "en") -> bytes:
    """Render a Report row into a PDF byte string in English, Kannada, or Hindi."""
    lang_code = lang if lang in LABELS else "en"
    labels = LABELS[lang_code]

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Register base Latin font and active Indic font, enabling HarfBuzz shaping
    _, latin_path = FONT_FILES["en"]
    pdf.add_font("NotoSans", style="", fname=str(latin_path))

    font_family = "NotoSans"
    if lang_code != "en":
        family_name, font_path = FONT_FILES[lang_code]
        if font_path.exists():
            pdf.add_font(family_name, style="", fname=str(font_path))
            font_family = family_name
            pdf.set_fallback_fonts(["NotoSans"])

    try:
        pdf.set_text_shaping(use_shaping_engine=True)
    except Exception:
        pass

    pdf.set_font(font_family, size=18)
    pdf.cell(0, 12, labels["heading"], new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("NotoSans", size=11)
    demo_tag = f" [{labels['demo']}]" if report.is_demo else ""
    pdf.set_font(font_family, size=12)
    pdf.cell(
        0,
        8,
        f"{labels['report_id']} #{report.id}{demo_tag}",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    status_text = labels.get(f"status_{report.status}", report.status)
    date_text = report.created_at.strftime("%Y-%m-%d %H:%M UTC")

    rows = [
        (labels["field"], report.field.name),
        (labels["date"], date_text),
        (labels["status"], status_text),
    ]
    for key, val in rows:
        pdf.set_font(font_family, size=12)
        pdf.multi_cell(0, 8, f"{key}: {val}", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_font("NotoSans", size=14)
    pdf.multi_cell(0, 8, report.title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font(font_family, size=12)
    pdf.multi_cell(0, 8, f"{labels['summary']}:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("NotoSans", size=12)
    pdf.multi_cell(0, 8, report.summary, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font(font_family, size=12)
    pdf.multi_cell(0, 8, f"{labels['next_step']}:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("NotoSans", size=12)
    pdf.multi_cell(0, 8, report.next_step, new_x="LMARGIN", new_y="NEXT")

    if report.latitude is not None and report.longitude is not None:
        pdf.ln(2)
        loc_desc = report.location_label or report.field.name
        pdf.set_font(font_family, size=11)
        pdf.multi_cell(
            0,
            7,
            f"{labels['location']}: {loc_desc} ({report.latitude:.5f}, {report.longitude:.5f})",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.ln(5)
    pdf.set_font(font_family, size=11)
    pdf.multi_cell(0, 7, labels["advice"], new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
