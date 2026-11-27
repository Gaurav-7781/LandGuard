"""
CSV and PDF export utilities for LandGuard Phase 4 Reports.
"""

import csv
import io
from django.http import HttpResponse

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def export_report_csv(report_data):
    """Export structured report_data as a UTF-8 CSV HttpResponse."""
    filename = f"landguard_{report_data['report_type']}_{report_data['generated_at'].strftime('%Y%m%d_%H%M')}.csv"
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    # Write UTF-8 BOM for clean Excel opening
    response.write('\ufeff')

    writer = csv.writer(response)
    writer.writerow(report_data['columns'])
    for row in report_data['rows']:
        writer.writerow(row)

    return response


def _add_page_number(canvas, doc):
    """Draw footer with page number on each PDF page."""
    canvas.saveState()
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(colors.HexColor('#6b7f90'))
    page_text = f"LandGuard — Page {doc.page}"
    canvas.drawRightString(doc.pagesize[0] - 15 * mm, 10 * mm, page_text)
    canvas.drawString(15 * mm, 10 * mm, "Confidential — Internal Administrative Decision Support")
    canvas.restoreState()


def export_report_pdf(report_data):
    """Export structured report_data as a professional Landscape A4 PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title=f"LandGuard — {report_data['title']}",
    )

    styles = getSampleStyleSheet()
    brand_style = ParagraphStyle(
        'LGBrand', parent=styles['Normal'],
        fontName='Helvetica-Bold', fontSize=10, textColor=colors.HexColor('#2563EB'), spaceAfter=2,
    )
    title_style = ParagraphStyle(
        'LGTitle', parent=styles['Heading1'],
        fontName='Helvetica-Bold', fontSize=16, textColor=colors.HexColor('#14243A'), spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        'LGMeta', parent=styles['Normal'],
        fontName='Helvetica', fontSize=8.5, textColor=colors.HexColor('#4a5568'), spaceAfter=2,
    )
    section_style = ParagraphStyle(
        'LGSection', parent=styles['Heading2'],
        fontName='Helvetica-Bold', fontSize=11, textColor=colors.HexColor('#14243A'), spaceBefore=10, spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        'LGCell', parent=styles['Normal'],
        fontName='Helvetica', fontSize=7.5, leading=9.5, textColor=colors.HexColor('#263445'),
    )
    header_cell_style = ParagraphStyle(
        'LGHeaderCell', parent=styles['Normal'],
        fontName='Helvetica-Bold', fontSize=7.5, leading=9.5, textColor=colors.white,
    )

    elements = [
        Paragraph('LANDGUARD — LAND ACQUISITION MONITORING SYSTEM', brand_style),
        Paragraph(report_data['title'], title_style),
        Paragraph(f"Generated: {report_data['generated_at'].strftime('%Y-%m-%d %H:%M %Z')}", meta_style),
        Paragraph(f"Filters: {report_data['filters_summary']}", meta_style),
        Spacer(1, 6 * mm),
    ]

    # Summary metrics strip
    if report_data['summary_cards']:
        card_headers = [Paragraph(f"<b>{c['label']}</b>", meta_style) for c in report_data['summary_cards']]
        card_vals = [
            Paragraph(f"<b><font size='12' color='#14243A'>{c['value']}</font></b>", styles['Normal'])
            for c in report_data['summary_cards']
        ]
        summary_table = Table([card_headers, card_vals], colWidths=[65 * mm] * len(report_data['summary_cards']))
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F5F7FA')),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E5E9EE')),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 6 * mm))

    # Main data table
    if report_data['rows']:
        table_data = [[Paragraph(str(col), header_cell_style) for col in report_data['columns']]]
        for row in report_data['rows']:
            table_data.append([Paragraph(str(val), cell_style) for val in row])

        avail_width = landscape(A4)[0] - 30 * mm
        col_width = avail_width / max(len(report_data['columns']), 1)
        main_table = Table(table_data, colWidths=[col_width] * len(report_data['columns']), repeatRows=1)
        main_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#14243A')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FAFC')]),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ]))
        elements.append(main_table)
    else:
        elements.append(Paragraph('No records match the selected report criteria.', meta_style))

    # Extra sections (e.g. document category breakdown)
    for sec in report_data.get('extra_sections', []):
        elements.append(Paragraph(sec['title'], section_style))
        sec_data = [[Paragraph(str(c), header_cell_style) for c in sec['columns']]]
        for r in sec['rows']:
            sec_data.append([Paragraph(str(v), cell_style) for v in r])
        sec_table = Table(sec_data, colWidths=[80 * mm, 35 * mm], repeatRows=1)
        sec_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#14243A')),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(sec_table)

    # Notes / limitations
    if report_data.get('notes'):
        elements.append(Spacer(1, 5 * mm))
        for note in report_data['notes']:
            elements.append(Paragraph(f"<i>Note: {note}</i>", meta_style))

    doc.build(elements, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    filename = f"landguard_{report_data['report_type']}_{report_data['generated_at'].strftime('%Y%m%d_%H%M')}.pdf"
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
