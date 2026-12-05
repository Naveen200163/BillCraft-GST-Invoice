from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def generate_invoice_pdf(invoice) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#000080")
    slate_dark = colors.HexColor("#0F172A")
    slate_muted = colors.HexColor("#475569")
    bg_light = colors.HexColor("#F8FAFC")
    border_color = colors.HexColor("#CBD5E1")

    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=navy,
        spaceAfter=2,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Normal"],
        fontSize=9,
        textColor=slate_muted,
        fontName="Helvetica-Bold",
        spaceAfter=3,
    )
    normal_style = ParagraphStyle(
        "CustomNormal",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=slate_dark,
        leading=13,
    )
    right_style = ParagraphStyle(
        "RightAlign",
        parent=normal_style,
        alignment=2,
    )

    elements = []

    # Business Profile Info
    profile = getattr(invoice.user, "business_profile", None)
    biz_name = profile.business_name if profile else invoice.user.username
    biz_gstin = f"GSTIN: {profile.gstin}" if (profile and profile.gstin) else "GSTIN: Unregistered"
    biz_address = profile.address.replace("\n", "<br/>") if (profile and profile.address) else ""
    biz_state = profile.state if profile else "Tamil Nadu"
    biz_contact = " | ".join(filter(None, [
        profile.phone if profile else "",
        profile.email if profile else invoice.user.email,
    ]))

    # Header Table (Business Details vs TAX INVOICE Meta)
    header_data = [
        [
            Paragraph(f"<b>{biz_name}</b>", ParagraphStyle("BizName", fontSize=14, textColor=slate_dark, spaceAfter=4)),
            Paragraph("<b>TAX INVOICE</b>", ParagraphStyle("TaxBadge", fontSize=18, textColor=navy, alignment=2)),
        ],
        [
            Paragraph(
                f"{biz_address}<br/>State: <b>{biz_state}</b><br/>{biz_gstin}<br/>{biz_contact}",
                normal_style,
            ),
            Paragraph(
                f"<b>Invoice #:</b> {invoice.invoice_number}<br/>"
                f"<b>Issue Date:</b> {invoice.issue_date.strftime('%d %b %Y')}<br/>"
                f"<b>Due Date:</b> {invoice.due_date.strftime('%d %b %Y')}<br/>"
                f"<b>Status:</b> {invoice.status.upper()}",
                right_style,
            ),
        ],
    ]

    header_table = Table(header_data, colWidths=[105 * mm, 75 * mm])
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("LINEBELOW", (0, 1), (-1, 1), 1.2, navy),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 12),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 8 * mm))

    # Bill To Section
    client = invoice.client
    client_gstin = f"GSTIN: {client.gstin}" if client.gstin else "GSTIN: N/A"
    client_addr = client.address.replace("\n", "<br/>") if client.address else ""
    tax_type = "Inter-State Supply (IGST)" if invoice.is_interstate else "Intra-State Supply (CGST + SGST)"

    bill_data = [
        [
            Paragraph("BILL TO", heading_style),
            Paragraph("SUPPLY DETAILS", ParagraphStyle("SupplyHead", parent=heading_style, alignment=2)),
        ],
        [
            Paragraph(
                f"<b>{client.name}</b><br/>{client_addr}<br/>State: <b>{client.state}</b><br/>{client_gstin}",
                normal_style,
            ),
            Paragraph(
                f"<b>Place of Supply:</b> {client.state}<br/>"
                f"<b>Tax Regime:</b> {tax_type}",
                right_style,
            ),
        ],
    ]
    bill_table = Table(bill_data, colWidths=[105 * mm, 75 * mm])
    bill_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), bg_light),
        ("BOX", (0, 0), (-1, -1), 0.5, border_color),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(bill_table)
    elements.append(Spacer(1, 8 * mm))

    # Items Table
    item_rows = [
        ["#", "Description", "HSN/SAC", "Qty", "Rate (Rs.)", "GST %", "Tax (Rs.)", "Total (Rs.)"]
    ]

    for idx, item in enumerate(invoice.items.all(), start=1):
        item_rows.append([
            str(idx),
            Paragraph(item.description, normal_style),
            item.hsn_code or "-",
            str(item.quantity),
            f"{item.unit_price:,.2f}",
            f"{item.gst_rate:.0f}%",
            f"{item.tax_amount:,.2f}",
            f"{item.total_amount:,.2f}",
        ])

    items_table = Table(
        item_rows,
        colWidths=[10 * mm, 56 * mm, 20 * mm, 14 * mm, 22 * mm, 16 * mm, 20 * mm, 22 * mm],
        repeatRows=1,
    )
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (3, -1), "CENTER"),
        ("ALIGN", (4, 0), (-1, -1), "RIGHT"),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
        ("GRID", (0, 0), (-1, -1), 0.4, border_color),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 6 * mm))

    # Tax Breakdown & Totals Box
    summary_rows = [
        ["Taxable Subtotal:", f"Rs. {invoice.subtotal:,.2f}"],
    ]
    if invoice.is_interstate:
        summary_rows.append(["IGST:", f"Rs. {invoice.igst_amount:,.2f}"])
    else:
        summary_rows.append(["CGST:", f"Rs. {invoice.cgst_amount:,.2f}"])
        summary_rows.append(["SGST:", f"Rs. {invoice.sgst_amount:,.2f}"])

    summary_rows.append(["Grand Total:", f"Rs. {invoice.grand_total:,.2f}"])

    summary_table = Table(summary_rows, colWidths=[45 * mm, 35 * mm], hAlign="RIGHT")
    summary_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -2), 9.5),
        ("TEXTCOLOR", (0, 0), (-1, -2), slate_muted),
        ("LINEABOVE", (0, -1), (-1, -1), 1, navy),
        ("BACKGROUND", (0, -1), (-1, -1), bg_light),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, -1), (-1, -1), 11),
        ("TEXTCOLOR", (0, -1), (-1, -1), navy),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(summary_table)

    # Notes Footer
    if invoice.notes:
        elements.append(Spacer(1, 10 * mm))
        elements.append(Paragraph("NOTES & TERMS", heading_style))
        elements.append(Paragraph(invoice.notes, normal_style))

    doc.build(elements)
    buffer.seek(0)
    return buffer