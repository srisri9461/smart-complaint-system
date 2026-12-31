# MUTHAYAMMAL COLLEGE OF ARTS AND SCIENCE (MCAS) — Digital Complaint Management System

A complete, responsive, end-to-end **Digital Complaint Management System** built for **Muthayammal College of Arts and Science (MCAS)** using **Python (Flask)**, **SQLite**, **HTML5**, **CSS3**, **JavaScript**, and **Bootstrap 5**.

> **Access Model:** Public student self-registration is disabled. All 20 demonstration student accounts (`24uca101`–`24uca120`) are initialized automatically in SQLite with hashed passwords (`name@123`), and administrators can create, edit, reset passwords for, activate, or deactivate student accounts.

---

## Sample Student Login Credentials (Demonstration)

All 20 sample student accounts use the default password **`name@123`**:

| Student ID | Student Name | Institutional Email | Default Password |
| :--- | :--- | :--- | :--- |
| `24uca101` | Arun Kumar | `24uca101@muthayammal.in` | `name@123` |
| `24uca102` | Priya | `24uca102@muthayammal.in` | `name@123` |
| `24uca103` | Karthik | `24uca103@muthayammal.in` | `name@123` |
| `24uca104` | Divya | `24uca104@muthayammal.in` | `name@123` |
| `24uca105` | Sanjay | `24uca105@muthayammal.in` | `name@123` |
| `24uca106` | Nandhini | `24uca106@muthayammal.in` | `name@123` |
| `24uca107` | Naveen | `24uca107@muthayammal.in` | `name@123` |
| `24uca108` | Harini | `24uca108@muthayammal.in` | `name@123` |
| `24uca109` | Praveen | `24uca109@muthayammal.in` | `name@123` |
| `24uca110` | Keerthana | `24uca110@muthayammal.in` | `name@123` |
| `24uca111` | Ajith | `24uca111@muthayammal.in` | `name@123` |
| `24uca112` | Monisha | `24uca112@muthayammal.in` | `name@123` |
| `24uca113` | Vignesh | `24uca113@muthayammal.in` | `name@123` |
| `24uca114` | Swetha | `24uca114@muthayammal.in` | `name@123` |
| `24uca115` | Dinesh | `24uca115@muthayammal.in` | `name@123` |
| `24uca116` | Abinaya | `24uca116@muthayammal.in` | `name@123` |
| `24uca117` | Rahul | `24uca117@muthayammal.in` | `name@123` |
| `24uca118` | Yazhini | `24uca118@muthayammal.in` | `name@123` |
| `24uca119` | Suresh | `24uca119@muthayammal.in` | `name@123` |
| `24uca120` | Dharani | `24uca120@muthayammal.in` | `name@123` |

---

## Features

### Student Portal
- **MCAS Branding & Logo**: Custom Dark Blue, Gold, and White **MCAS** academic emblem across all pages.
- **Student Login & Password Change**: Secure login using **Student ID** and **Password** (show/hide toggle, Forgot Password info, and in-dashboard **Change Password** modal).
- **Student Dashboard**: Welcome banner with Student ID & institutional email, KPI cards (Total, Pending, In Progress, Resolved), quick lookup bar, and searchable complaint history with resolution dates.
- **Complaint Submission Form**: Auto-populated Student ID, Name, and Email, 10 categories (`Infrastructure`, `Classroom`, `Laboratory`, `Library`, `Hostel`, `Canteen`, `Transportation`, `Faculty`, `Administration`, `Other`), subject, description, and responsive drag-and-drop / click-to-browse image upload (`JPG`, `JPEG`, `PNG`, max 5 MB) with live preview.
- **Complaint Tracking Page**: Search by Complaint ID, view full details, uploaded photo, official admin remarks, resolution date, and visual progress timeline.

### Admin Portal
- **Dedicated Admin Login**: Separate login portal protected by hashed credentials and session isolation.
- **Student Account Management**: View all 20+ student accounts, search by Student ID, add/edit students, reset passwords, and activate/deactivate accounts.
- **Complaint Management**: KPI cards, search by Complaint ID / Student ID / Name / Email, filter by category & status, **View**, **In Progress**, **Resolve**, **Reply via Gmail**, **Reject**, and **Delete** (with confirmation). Resolving saves `resolved_at` and triggers the MCAS resolution email.

---

## Running in VS Code

```powershell
# 1. Optional: create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables (copy .env.example to .env and edit)
copy .env.example .env

# 4. Start the application
py app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## Configuring Gmail Email Notifications

1. Copy `.env.example` to `.env`.
2. Enable **2-Step Verification** on the sender Google Account and create a **16-character Gmail App Password**.
3. Set the following in `.env`:
   ```ini
   ADMIN_EMAIL=admin-grievance@muthayammal.in
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USE_TLS=true
   MAIL_USERNAME=your-college-email@gmail.com
   MAIL_PASSWORD=your-16-char-app-password
   MAIL_SENDER_NAME=Muthayammal College of Arts and Science
   ```
4. Restart the application. All email attempts (successful or failed) are logged in the `email_logs` table and visible in the **Email History** tab of the Admin Dashboard with one-click retry.

---

## CLI Administration Commands

```powershell
# Create or update an admin account
flask --app app set-admin

# Provision an additional student account
flask --app app create-student
```
