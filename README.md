# BillCraft — GST Invoice & Billing Management System

# BillCraft — GST-Compliant Tax Invoice & Billing Generator

**Live Demo:** https://billcraft.pythonanywhere.com

BillCraft is a full-stack web application built with **Python** and **Django** that enables freelancers and small businesses to generate GST-compliant tax invoices, manage client directories, track payment statuses, and export official A4 PDF bills from a centralized dashboard.

---

## Key Features

- **User Authentication & Business Tax Profile:** Secure signup, login, and logout with password visibility toggles, allowing each user to configure their isolated Business Name, GSTIN, Office Address, and Home State.
- **Automated GST Calculation Engine:** Automatically classifies transactions into **Intra-State (CGST + SGST)** or **Inter-State (IGST)** based on the supplier's home state and the client's place of supply, with real-time JavaScript totals and `Decimal` backend precision.
- **Official Tax Invoice Voucher Layout:** Renders invoices in a structured, official document format (*Original for Recipient*) complete with HSN/SAC codes, tax regime classification, declaration, and authorised signatory block.
- **One-Click ReportLab PDF Export:** Generates and streams print-ready A4 PDF tax invoices directly from memory using `ReportLab` (`BytesIO`) without cluttering server storage.
- **Client Management & Payment Tracking:** Maintain a dedicated client directory, add multi-item invoices, and update payment statuses across `Unpaid`, `Paid`, and `Overdue` stages.
- **Billing Dashboard & Night/Day Mode UI:** Displays real-time KPIs for Paid Revenue, Pending Amount, Total Invoices, and Clients, paired with search/status filters and a persistent Night/Day theme switcher.

---

## Tech Stack

- **Backend:** Python 3, Django 5
- **PDF Generation:** `ReportLab` (`SimpleDocTemplate`, `Table`, `Paragraph`, `BytesIO`)
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons, Vanilla JavaScript
- **Database:** SQLite3 (Django ORM)

---

## Project Structure

```text
BillCraft-GST-Invoice/
├── billcraft/                  # Core Django project settings, root URLs, and WSGI config
├── invoices/                   # Main billing & GST application module
│   ├── templates/invoices/     # Night/Day mode Bootstrap 5 HTML templates
│   ├── admin.py                # Django admin registration with inline invoice items
│   ├── models.py               # BusinessProfile, Client, Invoice & InvoiceItem schemas
│   ├── pdf_utils.py            # ReportLab A4 official tax invoice PDF generator
│   ├── views.py                # Auth, dashboard KPIs, client CRUD, invoice & PDF views
│   └── urls.py                 # App-level URL routing
├── manage.py
├── requirements.txt
└── README.md
```
