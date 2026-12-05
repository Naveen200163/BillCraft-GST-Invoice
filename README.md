# BillCraft — GST Invoice & Billing Management System

**BillCraft** is a full-stack web application built with **Python** and **Django** that helps freelancers, consultants, and small businesses generate GST-compliant tax invoices, manage client directories, track payment statuses, and export official A4 PDF invoices.

- **Live Application:** [https://billcraft.pythonanywhere.com](https://billcraft.pythonanywhere.com)
- **Source Code:** [https://github.com/Naveen200163/BillCraft-GST-Invoice](https://github.com/Naveen200163/BillCraft-GST-Invoice)

---

## 1. What is BillCraft?

Manual invoicing often leads to tax calculation errors, inconsistent formatting, and difficulty tracking pending payments. BillCraft solves this by providing a centralized, user-isolated billing portal where businesses can configure their tax profile once and generate structured **CGST/SGST** or **IGST** invoices in seconds.

### Key Highlights
- **Automated Indian GST Engine:** Automatically detects Intra-State vs. Inter-State supply based on the supplier's home state and the client's place of supply.
- **Official Tax Invoice Layout:** Structured like an authentic tax voucher (*Original for Recipient*) with supplier/buyer GSTIN blocks, HSN/SAC codes, tax breakdowns, declaration, and authorised signatory section.
- **One-Click PDF Export:** Generates clean, print-ready A4 PDF tax invoices using **ReportLab**.
- **Night & Day Mode UI:** Built with **Bootstrap 5** featuring a persistent Dark/Light theme switcher and password visibility toggles.
- **Financial KPI Dashboard:** Real-time summary cards for Paid Revenue, Pending Amount, Total Invoices, and Active Clients with search and status filtering.

---

## 2. How It Works (Architecture & Tax Logic)

BillCraft follows Django's **MVT (Model-View-Template)** architecture paired with a modular PDF generation utility:

1. **Relational Data Modeling (`invoices/models.py`):**
   - `BusinessProfile`: Stores each user's company name, 15-digit GSTIN, contact details, office address, and home state.
   - `Client`: Stores client billing details, GSTIN, and state, isolated per logged-in user.
   - `Invoice` & `InvoiceItem`: Uses `DecimalField` precision (avoiding floating-point rounding errors) to compute line-item base amounts, tax slabs (`0%`, `5%`, `12%`, `18%`, `28%`), and grand totals.

2. **Automatic GST Split Logic:**
   - **Intra-State Supply** (`Business State == Client State`): Total GST is split equally into **CGST (50%)** and **SGST (50%)**.
   - **Inter-State Supply** (`Business State != Client State`): Full tax is applied under **IGST (100%)**.
   - Both the live JavaScript form calculator (`create_invoice.html`) and backend Django model properties (`models.py`) enforce this rule.

3. **PDF Generation Engine (`invoices/pdf_utils.py`):**
   - Streams a dynamically formatted A4 PDF directly into an in-memory `BytesIO` buffer using `ReportLab` (`SimpleDocTemplate`, `Table`, and `Paragraph`) without cluttering server storage.

---

## 3. How to Use the Application

### Step 1: Create an Account & Log In
1. Open [https://billcraft.pythonanywhere.com](https://billcraft.pythonanywhere.com) and click **Create an Account**.
2. Enter your username, email, and password (use the eye icon to verify your password) and register.

### Step 2: Configure Your Business Profile
1. Click **Business Profile** in the navigation bar (or the setup prompt on the dashboard).
2. Enter your **Business Name**, **GSTIN** (optional), **Home State**, and **Office Address**, then click **Save Details**.
   > *Note: Your Home State acts as the origin state for all automatic GST calculations.*

### Step 3: Add Clients
1. Navigate to the **Clients** page.
2. Fill in the client's name, state, GSTIN (optional), contact info, and billing address, then click **+ Save Client**.

### Step 4: Generate a GST Invoice
1. Click **+ New Invoice** in the top navigation bar.
2. Select a **Client** — the tax regime badge will automatically switch between `Intra-State: CGST + SGST` and `Inter-State: IGST`.
3. Add one or more line items with **Description**, **HSN/SAC code**, **Quantity**, **Rate**, and **GST %** (click **+ Add Item Row** for multiple items).
4. Review the live-calculated Subtotal, CGST/SGST or IGST, and Grand Total, then click **Save Invoice**.

### Step 5: Download PDF & Track Payments
1. On the invoice voucher page, click **Download Official PDF** to save the A4 tax invoice or **Print Bill** to print directly.
2. Once payment is received, change the status dropdown from `Unpaid` to `Paid` and click **Update Status** — your **Billing Dashboard** KPIs will update automatically.

---

## 4. Tech Stack

- **Backend:** Python 3, Django 5
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons, Vanilla JavaScript
- **PDF Engine:** ReportLab
- **Database:** SQLite3
- **Deployment:** PythonAnywhere

---

## 5. Local Installation & Setup

To run this project locally on your machine:

```bash
# 1. Clone the repository
git clone [https://github.com/Naveen200163/BillCraft-GST-Invoice.git](https://github.com/Naveen200163/BillCraft-GST-Invoice.git)
cd BillCraft-GST-Invoice

# 2. Create and activate a virtual environment
python -m venv myenv
myenv\Scripts\activate        # On Windows
# source myenv/bin/activate   # On macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run database migrations
python manage.py migrate

# 5. Start the development server
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser to access the application.
