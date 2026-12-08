# BillCraft — GST-Compliant Tax Invoice Generator

BillCraft is a full-stack web application built with Django and Django REST Framework for Indian businesses, freelancers, and MSMEs to generate Rule 46 GST-compliant tax invoices, manage client directories, and export print-ready A4 PDFs with integrated UPI payment QR codes.

**Live Application:** [https://billcraft.pythonanywhere.com](https://billcraft.pythonanywhere.com)

---

## Key Features

- **Rule 46 GST Compliance Engine:** Automated intra-state (`CGST + SGST`) and inter-state (`IGST`) tax calculation based on Place of Supply, HSN/SAC code tracking, Reverse Charge Mechanism (RCM) indicators, and slab-wise GST summary breakdowns.
- **Print-Ready A4 PDF Generation:** Server-side PDF rendering powered by ReportLab featuring business branding, itemized tax tables, automated amount-in-words conversion (`num2words`), bank details, terms and conditions, and authorized signatory image support.
- **Dynamic UPI QR Code Integration:** Automatically generates scannable UPI payment QR codes (`qrcode` + `Pillow`) embedded on invoices pre-filled with the payee UPI ID and exact invoice total.
- **Client & Business Workspace Management:** Centralized storage for business GSTIN, state codes, billing addresses, and reusable customer records.
- **RESTful API Support:** Structured Django REST Framework (DRF) endpoints for programmatic access to invoice and client data.
- **Multilingual & Responsive UI:** Clean Tailwind CSS interface supporting Dark/Light themes, password visibility toggles, and a built-in Indian language switcher (English, Tamil, Hindi, Telugu, Kannada, and Malayalam).

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python, Django, Django REST Framework (DRF) |
| **PDF & QR Processing** | ReportLab, Pillow, qrcode, num2words |
| **Frontend** | HTML5, Tailwind CSS, JavaScript |
| **Database** | SQLite3 |
| **Deployment** | PythonAnywhere |

---

## Project Structure

```text
BillCraft-GST-Invoice/
├── billcraft/              # Core Django project settings and URL routing
├── invoices/               # Main application (models, views, DRF serializers, PDF engine)
│   ├── migrations/         # Database schema migrations
│   ├── templates/          # Responsive HTML templates (auth, dashboard, invoice builder)
│   ├── models.py           # BusinessProfile, Customer, Product, Invoice, InvoiceItem models
│   ├── pdf_utils.py        # ReportLab A4 PDF layout, slab summary, and UPI QR generator
│   ├── views.py            # Web views and REST API endpoints
│   └── urls.py             # App-level URL routes
├── manage.py               # Django CLI utility
└── requirements.txt        # Python package dependencies
```

---

## Local Setup & Installation

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/Naveen200163/BillCraft-GST-Invoice.git](https://github.com/Naveen200163/BillCraft-GST-Invoice.git)
   cd BillCraft-GST-Invoice
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux / macOS
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Apply database migrations and start the development server:**
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

5. Open `http://127.0.0.1:8000/` in your browser to create a workspace and generate invoices.

---

## Author

**Naveen Kumar V**  
GitHub: [github.com/Naveen200163](https://github.com/Naveen200163)