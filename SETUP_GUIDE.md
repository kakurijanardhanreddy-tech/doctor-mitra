# Hospital Website: Setup Guide

These steps are for a **Windows 10 or 11 (64-bit)** computer. If you use a Mac or Linux, tell me and I will give you those steps.

Do the steps in order. If any step shows an error, **stop**, take a screenshot, and send it to me.

---

## Step 1: Install three programs

### 1A. Python (the programming language)
1. Open https://www.python.org/downloads/release/python-31316/
2. Scroll to **Files** and download **Windows installer (64-bit)**.
3. Run it. **Tick "Add python.exe to PATH"** at the bottom, then click **Install Now**.

This version is chosen because it was tested for compatibility with the project packages and still has a Windows installer. It is fine for learning on your computer. Before the website goes live, we will update to the newest safe version.

### 1B. MySQL (the database, where information is saved)
1. Open https://dev.mysql.com/downloads/mysql/8.4.html
2. Choose **Microsoft Windows** and download the **MSI Installer**. If asked to log in, click **No thanks, just start my download**.
3. Run it and choose **Typical**.
4. When the **MySQL Configurator** opens, keep the default choices (port `3306`, run as a Windows service).
5. It asks for a **root password**. Root is the database's main administrator. Choose a strong password and write it down safely.
6. Finish all screens.

If Windows says a "Visual C++" file is missing, install the **x64** "Microsoft Visual C++ Redistributable" from Microsoft's website and run the MySQL installer again.

### 1C. VS Code (where you view and edit files)
Download it from https://code.visualstudio.com and install with the default choices.

---

## Step 2: Open the project
1. Create the folder `C:\Projects`.
2. Right-click `hospital_project.zip`, choose **Extract All**, type `C:\Projects` as the destination, and click **Extract**.
3. Open VS Code. Click **File > Open Folder** and choose `C:\Projects\hospital_project`.

You should see `manage.py` directly in the file list on the left.

---

## Step 3: Create the database
1. In the Windows Start menu, open **MySQL 8.4 Command Line Client**.
2. Type your **root password** and press Enter. You will see `mysql>`.
3. In the lines below, replace `ChooseYourOwnPassword` with a new password of your choice (do not use the `'` character). Then paste the lines one at a time, pressing Enter after each.

```sql
CREATE DATABASE hospital_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'hospital_user'@'localhost' IDENTIFIED BY 'ChooseYourOwnPassword';
GRANT ALL PRIVILEGES ON hospital_db.* TO 'hospital_user'@'localhost';
GRANT ALL PRIVILEGES ON test_hospital_db.* TO 'hospital_user'@'localhost';
```

Expected after each line: `Query OK`.

The last line lets the automatic tests create a temporary practice database. Type `exit` to close.

---

## Step 4: Prepare Python
A **terminal** is a window where you type commands. In VS Code click **Terminal > New Terminal**. Next to the **+** button in the terminal panel, click the small arrow and choose **Command Prompt**.

Run these one at a time (type or paste, then press Enter):

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

- The first command makes a private toolbox for this project.
- The second switches it on. You should now see `(venv)` at the start of the line.
- The third installs the tools. Expected near the end: `Successfully installed ...`

**Every time you open a new terminal, run `venv\Scripts\activate` again.**

---

## Step 5: Create your private settings file

```bat
python create_env.py
```

Type the `hospital_user` password from Step 3 (**not** the root password). Nothing appears while typing. Press Enter.

Expected: `Done. The .env file was created.`

The `.env` file holds secrets. **Never share it or upload it to GitHub.**

You will change the hospital name, phone, email and address later in the admin panel.

---

## Step 6: Create the tables

```bat
python manage.py migrate
```

Expected: many lines ending in `OK`.

---

## Step 7: Run the automatic tests

```bat
python manage.py test
```

Expected near the end:

```
Ran 40 tests in ...s
OK
```

---

## Step 8: Create your administrator account

```bat
python manage.py createsuperuser
```

Enter your email, full name, and a password twice (nothing appears while typing passwords).

Expected: `Superuser created successfully.`

---

## Step 9: Start the website

```bat
python manage.py runserver
```

Expected: a line containing `http://127.0.0.1:8000/`. A yellow "development server" warning is normal.

Open http://127.0.0.1:8000/ in your browser. To stop the website, click in the terminal and press **Ctrl + C**.

This address works only on your own computer. Putting the site on the internet comes later.

---

## Step 10: Check that everything works

| What to do | What should happen |
|---|---|
| Click each menu tab | Each opens its own page and is highlighted |
| Make the window narrow | A menu button appears and opens the menu |
| Click **Book an Appointment**, fill the form, submit | A page shows your Appointment ID |
| Open http://127.0.0.1:8000/admin/ and click **Appointments** | Your request is listed as Pending |

---

## Adding and changing details (hospital owner)

Open http://127.0.0.1:8000/admin/ and log in. Click an item, make your change, and press **Save**. Reload the website to see it.

| To change | Open in admin |
|---|---|
| Name, logo, headline, about text, address, map link, hours, phones, emails, social links, colours | **Hospital details** |
| Scrolling messages | **Announcements** |
| Photos | **Hospital photos** |
| Departments | **Departments** |
| Doctors | **Doctors** (tick **Verified**, or the doctor stays hidden) |
| Lab tests and facilities | **Lab services and facilities** |
| Patient reviews (only real ones, with permission) | **Patient reviews** |
| News and health tips | **Articles** |
| Privacy Policy and Terms | **Pages** |
| Appointment requests | **Appointments** |
| Contact form messages and email list | **Contact messages**, **Subscribers** |
| WhatsApp results | **WhatsApp messages** |

**Confirm an appointment:** open **Appointments**, tick it, choose **Confirm selected appointments**, click **Go**. Reject, cancel and complete work the same way. To reschedule, open the appointment, change the date or time, and save.

**Photos:** choose where each appears. Top of home page shows the first 3. About Us shows the first 1 (also beside the home page form). Gallery photos appear on the About Us page. JPG, PNG or WebP up to 10 MB. Upload only photos you have permission to publish.

The administrator login has full control. Give it only to a trusted person. Back up the database and the `media` folder.

---

## WhatsApp setup

Until you finish this, bookings are saved but **no WhatsApp message is sent**. The admin panel shows `Not sent: WhatsApp not set up`.

1. Go to https://developers.facebook.com, log in, and create an app for business use. Add **WhatsApp**. Connect or create your Meta business account.
2. In the app's WhatsApp **API Setup** screen, copy the **Phone number ID**. For first trials use Meta's test number and add your own phone as an allowed recipient.
3. In **WhatsApp Manager > Message templates**, create a template:
   - Category: **Utility**. Name: `appointment_update`. Language: **English** (code `en`).
   - Body (paste exactly, and give sample values when asked):

```text
Hello {{1}}, here is your appointment update from {{2}}.

Appointment ID: {{3}}
Department: {{4}}
Doctor: {{5}}
Date: {{6}}
Time: {{7}}
Status: {{8}}

Please arrive 10 minutes before a confirmed visit. Reply STOP to stop these messages. Thank you.
```

4. Submit it and wait for **Approved**. Meta may ask for changes or business verification, and may charge per message.
5. Get an access token. The token on the API Setup screen expires quickly and is only for trials. For real use, create a **System User** in Meta Business settings and generate a token with `whatsapp_business_messaging` and `whatsapp_business_management` permissions.
6. Open `.env` in VS Code. Add these lines (or change them if present):

```text
DEFAULT_COUNTRY_CODE=91
WHATSAPP_ENABLED=True
WHATSAPP_ACCESS_TOKEN=paste-token-here
WHATSAPP_PHONE_NUMBER_ID=paste-id-here
WHATSAPP_TEMPLATE_NAME=appointment_update
WHATSAPP_TEMPLATE_LANGUAGE=en
WHATSAPP_API_VERSION=v26.0
WHATSAPP_APP_SECRET=
WHATSAPP_VERIFY_TOKEN=
```

7. Restart the website. Book an appointment using your allowed phone number and tick the WhatsApp box.

**Never send your token to anyone, including in a chat or screenshot.**

### Delivery reports and STOP replies (after the site is online)
Meta can only reach a public `https` address, so this does not work on `127.0.0.1`. After deployment, set `WHATSAPP_APP_SECRET` (from the app's basic settings) and `WHATSAPP_VERIFY_TOKEN` (any long secret you invent). In Meta's webhook settings enter `https://YOUR-DOMAIN/webhooks/whatsapp/` and the same verify token, and subscribe to **messages**. Until then, a message can show only **Accepted**, which does not prove delivery.

### Sending failed messages again
Run `python manage.py send_whatsapp`, or tick messages in **WhatsApp messages** and choose **Send selected messages again**. Messages marked **Unknown** are not retried by the command, because the patient may already have received them. Automatic retries and reminders are not built yet.

---

## Updating from an earlier version

1. Stop the website with **Ctrl + C**. Keep a copy of your project folder as a backup.
2. Extract the new zip to `C:\Projects` and choose **Replace the files**. Your `.env`, photos and database stay.
3. In the terminal run:

```bat
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py test
python manage.py runserver
```

---

## What each file does

| File or folder | Purpose |
|---|---|
| `config/settings.py` | Main settings and database connection |
| `config/urls.py` | List of web addresses |
| `accounts/` | User accounts and roles |
| `dashboard/` | Website pages and editable content |
| `doctors/` | Departments and doctors |
| `appointments/` | Booking form and appointment records |
| `notifications/` | WhatsApp message records and retries |
| `integrations/` | Connection to Meta WhatsApp |
| `templates/` | The page layouts (HTML) |
| `static/css/style.css` | Colours and design |
| `static/js/main.js` | Animations and booking form behaviour |
| `static/vendor/` | Ready-made design tools (Bootstrap, AOS, fonts) |
| `create_env.py` | Makes your private settings file |

---

## Common errors

| Message | Fix |
|---|---|
| `'python' is not recognized` | Reinstall Python and tick "Add python.exe to PATH", then reopen VS Code |
| `No module named 'django'` | Run `venv\Scripts\activate`, then try again |
| `Access denied for user 'hospital_user'` | The password in `.env` (`DB_PASSWORD`) does not match Step 3 |
| `Can't connect to MySQL server` | Open Windows **Services** and start the MySQL service |
| `SECRET_KEY is missing` | Run Step 5 |
