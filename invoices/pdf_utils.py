from decimal import Decimal
from io import BytesIO
from urllib.parse import quote
from xml.sax.saxutils import escape

import qrcode
from num2words import num2words
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .validators import GST_STATE_CODES

NAVY_HEADER = colors.HexColor("#0F172A")
SLATE_SUBHEADER = colors.HexColor("#F1F5F9")
BORDER_COLOR = colors.HexColor("#CBD5E1")
MUTED_TEXT = colors.HexColor("#475569")


def _build_upi_qr(upi_id, company_name, amount, invoice_number):
    upi_uri = (
        f"upi://pay?pa={upi_id}"
        f"&pn={quote(company_name)}"
        f"&am={amount:.2f}&cu=INR"
        f"&tn={quote(invoice_number)}"
    )
    qr = qrcode.QRCode(box_size=4, border=1)
    qr.add_data(upi_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return Image(buffer, width=76, height=76)


def _draw_watermark_and_border(canvas, doc, is_cancelled=False):
    canvas.saveState()
    # Subtle outer page frame
    canvas.setStrokeColor(BORDER_COLOR)
    canvas.setLineWidth(0.8)
    canvas.rect(24, 24, A4[0] - 48, A4[1] - 48)

    if is_cancelled:
        canvas.translate(A4[0] / 2, A4[1] / 2)
        canvas.rotate(42)
        canvas.setFont("Helvetica-Bold", 68)
        canvas.setFillColor(colors.Color(0.85, 0.15, 0.15, alpha=0.16))
        canvas.drawCentredString(0, 0, "CANCELLED")
    canvas.restoreState()


def generate_invoice_pdf(invoice):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=28,
        rightMargin=28,
        topMargin=26,
        bottomMargin=26,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        alignment=TA_CENTER,
        textColor=NAVY_HEADER,
        spaceAfter=6,
    )
    box_heading = ParagraphStyle(
        "BoxHeading",
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )
    cell_normal = ParagraphStyle(
        "CellNormal",
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        textColor=colors.black,
    )
    cell_bold = ParagraphStyle(
        "CellBold",
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.black,
    )
    cell_right = ParagraphStyle(
        "CellRight",
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        alignment=TA_RIGHT,
    )
    cell_right_bold = ParagraphStyle(
        "CellRightBold",
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        alignment=TA_RIGHT,
    )
    small_note = ParagraphStyle(
        "SmallNote",
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        textColor=MUTED_TEXT,
    )

    elements = []
    profile = getattr(invoice.user, "businessprofile", None)
    customer = invoice.customer

    # 1. Centered TAX INVOICE Title (Auditor Correction #1)
    elements.append(Paragraph("TAX INVOICE", title_style))

    # 2. Separate Supplier & Buyer Boxes (Auditor Correction #2)
    seller_name = escape(profile.company_name) if profile else escape(invoice.user.username)
    seller_addr = escape(profile.address).replace("\n", "<br/>") if profile else "-"
    seller_gstin = escape(profile.gstin) if profile else "Not Configured"
    seller_state_code = profile.state_code if profile else "33"
    seller_state_name = GST_STATE_CODES.get(seller_state_code, "")
    seller_phone = escape(profile.phone) if profile else "-"

    buyer_name = escape(customer.name)
    buyer_addr = escape(customer.billing_address).replace("\n", "<br/>")
    buyer_gstin = escape(customer.gstin) if customer.gstin else "Unregistered (B2C)"
    pos_code = invoice.place_of_supply
    pos_name = GST_STATE_CODES.get(pos_code, "")
    buyer_phone = escape(customer.phone) if customer.phone else "-"

    supplier_body = Paragraph(
        f"<b>{seller_name}</b><br/>"
        f"{seller_addr}<br/>"
        f"<b>GSTIN:</b> {seller_gstin}<br/>"
        f"<b>State:</b> {seller_state_code} - {seller_state_name} | <b>Ph:</b> {seller_phone}",
        cell_normal,
    )
    buyer_body = Paragraph(
        f"<b>{buyer_name}</b><br/>"
        f"{buyer_addr}<br/>"
        f"<b>GSTIN:</b> {buyer_gstin}<br/>"
        f"<b>Place of Supply:</b> {pos_code} - {pos_name} | <b>Ph:</b> {buyer_phone}",
        cell_normal,
    )

    party_table = Table(
        [
            [
                Paragraph("SUPPLIER DETAILS", box_heading),
                Paragraph("RECIPIENT / BUYER DETAILS", box_heading),
            ],
            [supplier_body, buyer_body],
        ],
        colWidths=[269.5, 269.5],
    )
    party_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY_HEADER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOX", (0, 0), (0, -1), 0.7, BORDER_COLOR),
            ("BOX", (1, 0), (1, -1), 0.7, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(party_table)
    elements.append(Spacer(1, 5))

    # 3. Compact Metadata Row so Invoice Fits on 1 Page (Auditor Correction #3)
    due_str = invoice.due_date.strftime("%d-%b-%Y") if invoice.due_date else "-"
    rev_str = "Yes" if invoice.reverse_charge else "No"
    meta_table = Table(
        [
            [
                Paragraph(f"<b>Invoice No:</b> {escape(invoice.invoice_number)}", cell_normal),
                Paragraph(f"<b>Date:</b> {invoice.invoice_date.strftime('%d-%b-%Y')}", cell_normal),
                Paragraph(f"<b>Due:</b> {due_str}", cell_normal),
                Paragraph(f"<b>Mode:</b> {escape(invoice.payment_mode)}", cell_normal),
                Paragraph(f"<b>Rev. Charge:</b> {rev_str}", cell_normal),
            ]
        ],
        colWidths=[122, 96, 92, 139, 90],
    )
    meta_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SLATE_SUBHEADER),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 6))

    # 4. Line Items Table (Total width = 539 pts)
    item_headers = [
        Paragraph("#", box_heading),
        Paragraph("Description of Goods / Services", box_heading),
        Paragraph("HSN/SAC", box_heading),
        Paragraph("Qty", box_heading),
        Paragraph("Rate", box_heading),
        Paragraph("Disc%", box_heading),
        Paragraph("Taxable", box_heading),
        Paragraph("GST%", box_heading),
        Paragraph("Total", box_heading),
    ]
    item_rows = [item_headers]

    for idx, item in enumerate(invoice.items.all(), start=1):
        line_total = item.taxable_value + item.cgst_amount + item.sgst_amount + item.igst_amount
        item_rows.append([
            Paragraph(str(idx), cell_normal),
            Paragraph(escape(item.description), cell_normal),
            Paragraph(f"{escape(item.hsn_sac)} ({item.code_type})", cell_normal),
            Paragraph(f"{item.quantity:g}", cell_right),
            Paragraph(f"{item.unit_price:,.2f}", cell_right),
            Paragraph(f"{item.discount_percent:g}%", cell_right),
            Paragraph(f"{item.taxable_value:,.2f}", cell_right),
            Paragraph(f"{item.gst_rate:g}%", cell_right),
            Paragraph(f"{line_total:,.2f}", cell_right_bold),
        ])

    items_table = Table(
        item_rows,
        colWidths=[22, 165, 64, 34, 56, 36, 64, 36, 62],
        repeatRows=1,
    )
    items_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY_HEADER),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    elements.append(items_table)
    elements.append(Spacer(1, 6))

    # 5. Bottom Slab-Wise Tax Breakup Box (Left) + Grand Totals Box (Right) (Auditor Correction #4)
    slabs = invoice.get_tax_slab_summary()
    if invoice.is_inter_state:
        slab_rows = [[
            Paragraph("GST Slab", box_heading),
            Paragraph("Taxable Val", box_heading),
            Paragraph("IGST Amt", box_heading),
            Paragraph("Total Tax", box_heading),
        ]]
        for rate, data in slabs.items():
            slab_rows.append([
                Paragraph(f"{rate:g}% IGST", cell_normal),
                Paragraph(f"{data['taxable']:,.2f}", cell_right),
                Paragraph(f"{data['igst']:,.2f}", cell_right),
                Paragraph(f"{data['total_tax']:,.2f}", cell_right_bold),
            ])
        slab_rows.append([
            Paragraph("<b>Total</b>", cell_bold),
            Paragraph(f"{invoice.subtotal:,.2f}", cell_right_bold),
            Paragraph(f"{invoice.total_tax:,.2f}", cell_right_bold),
            Paragraph(f"{invoice.total_tax:,.2f}", cell_right_bold),
        ])
        slab_table = Table(slab_rows, colWidths=[65, 95, 85, 90])
    else:
        slab_rows = [[
            Paragraph("GST Slab", box_heading),
            Paragraph("Taxable", box_heading),
            Paragraph("CGST", box_heading),
            Paragraph("SGST", box_heading),
            Paragraph("Total Tax", box_heading),
        ]]
        tot_cgst = Decimal("0.00")
        tot_sgst = Decimal("0.00")
        for rate, data in slabs.items():
            tot_cgst += data["cgst"]
            tot_sgst += data["sgst"]
            slab_rows.append([
                Paragraph(f"{rate:g}%", cell_normal),
                Paragraph(f"{data['taxable']:,.2f}", cell_right),
                Paragraph(f"{data['cgst']:,.2f}", cell_right),
                Paragraph(f"{data['sgst']:,.2f}", cell_right),
                Paragraph(f"{data['total_tax']:,.2f}", cell_right_bold),
            ])
        slab_rows.append([
            Paragraph("<b>Total</b>", cell_bold),
            Paragraph(f"{invoice.subtotal:,.2f}", cell_right_bold),
            Paragraph(f"{tot_cgst:,.2f}", cell_right_bold),
            Paragraph(f"{tot_sgst:,.2f}", cell_right_bold),
            Paragraph(f"{invoice.total_tax:,.2f}", cell_right_bold),
        ])
        slab_table = Table(slab_rows, colWidths=[48, 74, 70, 70, 73])

    slab_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY_HEADER),
            ("BACKGROUND", (0, -1), (-1, -1), SLATE_SUBHEADER),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ])
    )

    totals_rows = [
        [Paragraph("Taxable Subtotal:", cell_normal), Paragraph(f"Rs. {invoice.subtotal:,.2f}", cell_right)],
        [Paragraph("Total GST:", cell_normal), Paragraph(f"Rs. {invoice.total_tax:,.2f}", cell_right)],
        [Paragraph("Round Off:", cell_normal), Paragraph(f"Rs. {invoice.round_off:+.2f}", cell_right)],
        [Paragraph("<b>Grand Total:</b>", cell_bold), Paragraph(f"Rs. {invoice.grand_total:,.2f}", cell_right_bold)],
    ]
    totals_table = Table(totals_rows, colWidths=[106, 92])
    totals_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, -1), (-1, -1), SLATE_SUBHEADER),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ])
    )

    summary_wrapper = Table([[slab_table, totals_table]], colWidths=[341, 198])
    summary_wrapper.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    elements.append(summary_wrapper)
    elements.append(Spacer(1, 5))

    # 6. Amount in Words Strip
    words = num2words(int(invoice.grand_total), lang="en_IN").title()
    words_table = Table(
        [[Paragraph(f"<b>Amount in Words:</b> Rupees {escape(words)} Only", cell_normal)]],
        colWidths=[539],
    )
    words_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SLATE_SUBHEADER),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(words_table)
    elements.append(Spacer(1, 6))

    # 7. Footer: Dynamic UPI QR + Bank Details (Left) & Authorized Signatory (Right)
    bank_text = escape(profile.bank_details).replace("\n", "<br/>") if (profile and profile.bank_details) else "UPI / Bank Transfer Accepted"
    upi_id = profile.upi_id.strip() if (profile and profile.upi_id) else ""

    if upi_id and invoice.status != "CANCELLED" and invoice.grand_total > 0:
        qr_img = _build_upi_qr(upi_id, seller_name, invoice.grand_total, invoice.invoice_number)
        left_footer = Table(
            [[
                qr_img,
                Paragraph(
                    f"<b>Scan &amp; Pay via UPI</b><br/>"
                    f"UPI ID: {escape(upi_id)}<br/>"
                    f"<b>Bank Details:</b><br/>{bank_text}",
                    small_note,
                ),
            ]],
            colWidths=[84, 255],
        )
        left_footer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    else:
        left_footer = Paragraph(f"<b>Payment &amp; Bank Details:</b><br/>{bank_text}", small_note)

    sig_elements = [Paragraph(f"For <b>{seller_name}</b>", ParagraphStyle("SigTop", parent=cell_bold, alignment=TA_RIGHT))]
    if profile and profile.signature:
        try:
            sig_img = Image(profile.signature.path, width=95, height=34)
            sig_img.hAlign = "RIGHT"
            sig_elements.append(sig_img)
        except Exception:
            sig_elements.append(Spacer(1, 34))
    else:
        sig_elements.append(Spacer(1, 34))
    sig_elements.append(Paragraph("Authorized Signatory", ParagraphStyle("SigBot", parent=small_note, alignment=TA_RIGHT)))

    footer_table = Table([[left_footer, sig_elements]], colWidths=[349, 190])
    footer_table.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(footer_table)

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_watermark_and_border(c, d, invoice.status == "CANCELLED"),
        onLaterPages=lambda c, d: _draw_watermark_and_border(c, d, invoice.status == "CANCELLED"),
    )
    buffer.seek(0)
    return buffer