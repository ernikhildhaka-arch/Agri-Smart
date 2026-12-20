"""PDF farm report generator using ReportLab."""
import os
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils import timezone
from django.utils.formats import date_format
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .language import display, hindi
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def _styles():
    title = ParagraphStyle('T', fontName='Helvetica-Bold', fontSize=20, leading=24, textColor=colors.HexColor('#14532d'), alignment=TA_CENTER)
    sub = ParagraphStyle('Sub', fontName='Helvetica', fontSize=10, leading=14, textColor=colors.HexColor('#475569'), alignment=TA_CENTER)
    h1 = ParagraphStyle('H1', fontName='Helvetica-Bold', fontSize=13, leading=17, textColor=colors.HexColor('#166534'), spaceBefore=14, spaceAfter=6)
    h2 = ParagraphStyle('H2', fontName='Helvetica-Bold', fontSize=10, leading=14, textColor=colors.HexColor('#1e293b'), spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle('B', fontName='Helvetica', fontSize=9, leading=13, textColor=colors.HexColor('#334155'))
    th = ParagraphStyle('TH', fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=colors.white)
    td = ParagraphStyle('TD', fontName='Helvetica', fontSize=8.5, leading=11, textColor=colors.HexColor('#1e293b'))
    if hindi():
        if 'FarmHindi' not in pdfmetrics.getRegisteredFontNames():
            candidates = (os.getenv('HINDI_FONT'), 'C:/Windows/Fonts/Nirmala.ttc',
                          '/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf',
                          '/System/Library/Fonts/Kohinoor.ttc')
            font = next((path for path in candidates if path and Path(path).is_file()), None)
            if not font:
                raise FileNotFoundError('Set HINDI_FONT to a Devanagari TrueType font')
            pdfmetrics.registerFont(TTFont('FarmHindi', font))
            pdfmetrics.registerFontFamily('FarmHindi', normal='FarmHindi', bold='FarmHindi')
        for style in (title, sub, h1, h2, body, th, td):
            style.fontName = 'FarmHindi'
            style.shaping = True
            style.leading = style.fontSize * 1.65
    return title, sub, h1, h2, body, th, td


def _table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#166534')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ])


def generate_farm_report(user, farms, expenses, recommendations, weather_data=None):
    """Generate a full farm report PDF. Returns bytes."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    title, sub, h1, h2, body, th, td = _styles()
    els = []

    today = date_format(timezone.localdate(), 'd F Y')
    full_name = escape(user.get_full_name() or user.username)
    def label(key):
        return escape(str(display(key)))
    def pair(key, value):
        return f'<b>{label(key)}</b> · {escape(str(value))}'
    def amount(value):
        return f'{"₹" if hindi() else "Rs."} {value:,.2f}'

    els.append(Paragraph(label('AGRI SMART AI'), title))
    els.append(Spacer(1, 4))
    els.append(Paragraph(f'{label("Farm Report")} · {full_name} · {today}', sub))
    els.append(Spacer(1, 6))
    els.append(HRFlowable(width='100%', thickness=1.5, color=colors.HexColor('#16a34a'), spaceAfter=12))

    # Profile
    profile = getattr(user, 'farmer_profile', None)
    if profile:
        els.append(Paragraph(label('Farmer Profile'), h1))
        els.append(Paragraph(pair('Name', user.get_full_name() or user.username), body))
        for key, value in [('State', profile.state), ('District', profile.district),
                           ('Phone', profile.phone), ('Category', profile.category or display('General'))]:
            els.append(Paragraph(pair(key, value or display('Not set')), body))
        els.append(Spacer(1, 8))

    # Farms
    els.append(Paragraph(label('Farm Details'), h1))
    if farms:
        farm_data = [[Paragraph(label(h), th) for h in ['Farm Name', 'Area', 'Soil Type', 'Irrigation', 'Location', 'Current Crop']]]
        for f in farms:
            farm_data.append([
                Paragraph(escape(f.name), td),
                Paragraph(f'{f.area_acres} {label("acres")}', td),
                Paragraph(label(f.soil_type), td),
                Paragraph(label(f.irrigation_type), td),
                Paragraph(escape(f.location), td),
                Paragraph(label(f.current_crop or '—'), td),
            ])
        t = Table(farm_data, colWidths=[90, 55, 70, 70, 100, 70])
        t.setStyle(_table_style())
        els.append(t)
    else:
        els.append(Paragraph(label('No farms registered yet.'), body))
    els.append(Spacer(1, 8))

    # Expenses summary
    els.append(Paragraph(label('Expense Summary'), h1))
    if expenses.exists():
        from django.db.models import Sum
        total = expenses.aggregate(v=Sum('amount'))['v'] or 0
        els.append(Paragraph(pair('Recorded expenses', amount(total)), body))
        els.append(Spacer(1, 4))

        breakdown = expenses.values('category').annotate(total=Sum('amount')).order_by('category')
        if breakdown:
            exp_data = [[Paragraph(label(h), th) for h in ['Category', 'Total Amount']]]
            for row in breakdown:
                exp_data.append([
                    Paragraph(label(row['category'].title()), td),
                    Paragraph(amount(row['total']), td),
                ])
            t = Table(exp_data, colWidths=[200, 150])
            t.setStyle(_table_style())
            els.append(t)

        els.append(Spacer(1, 4))
        els.append(Paragraph(label('Recent Expenses (Last 10)'), h2))
        recent = expenses.order_by('-date')[:10]
        rec_data = [[Paragraph(label(h), th) for h in ['Date', 'Category', 'Note', 'Amount']]]
        for e in recent:
            rec_data.append([
                Paragraph(str(e.date), td),
                Paragraph(label(e.get_category_display()), td),
                Paragraph(escape(e.note or '-'), td),
                Paragraph(amount(e.amount), td),
            ])
        t = Table(rec_data, colWidths=[80, 100, 180, 90])
        t.setStyle(_table_style())
        els.append(t)
    else:
        els.append(Paragraph(label('No expenses recorded yet.'), body))
    els.append(Spacer(1, 8))

    # Crop Recommendations
    els.append(Paragraph(label('Crop Recommendations'), h1))
    if recommendations.exists():
        rec_list = recommendations[:5]
        cr_data = [[Paragraph(label(h), th) for h in ['Date', 'Crop', 'Source', 'Confidence']]]
        for r in rec_list:
            conf = f'{r.confidence:.0%}' if r.confidence is not None else '—'
            cr_data.append([
                Paragraph(date_format(r.created_at, 'd M Y'), td),
                Paragraph(label(r.crop), td),
                Paragraph(label(r.source.title()), td),
                Paragraph(conf, td),
            ])
        t = Table(cr_data, colWidths=[90, 120, 100, 80])
        t.setStyle(_table_style())
        els.append(t)
    else:
        els.append(Paragraph(label('No crop recommendations generated yet.'), body))
    els.append(Spacer(1, 8))

    # Weather snapshot
    if weather_data:
        els.append(Paragraph(label('Current Weather Snapshot'), h1))
        for key, value, unit in [
            ('Location', weather_data['location'], ''),
            ('Source', display(weather_data['source'].title()), ''),
            ('Temperature', weather_data['temperature'], display('°C')),
            ('Feels like', weather_data.get('feels_like', '—'), display('°C')),
            ('Humidity', weather_data['humidity'], '%'),
            ('Rainfall', weather_data['rainfall'], display('mm')),
            ('Wind', weather_data['wind_speed'], display('km/h')),
            ('Condition', display(weather_data['condition']), ''),
        ]:
            els.append(Paragraph(pair(key, f'{value} {unit}'), body))
        if weather_data.get('alerts'):
            els.append(Spacer(1, 4))
            els.append(Paragraph(label('Weather Alerts'), body))
            for alert in weather_data['alerts']:
                els.append(Paragraph(label(alert), body))
    els.append(Spacer(1, 12))

    # Footer
    els.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#e2e8f0'), spaceAfter=8))
    footer = ParagraphStyle('Footer', fontName='Helvetica', fontSize=7.5, leading=10, textColor=colors.HexColor('#94a3b8'), alignment=TA_CENTER)
    if hindi():
        footer.fontName = 'FarmHindi'
        footer.shaping = True
        footer.leading = 14
    els.append(Paragraph(label('For planning support only.'), footer))

    doc.build(els)
    buf.seek(0)
    return buf.read()
