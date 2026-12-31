import datetime as dt
from urllib.parse import urlencode
import os
import html
import smtplib
import sqlite3
from pathlib import Path

import yagmail
import dotenv


dotenv.load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def add_params(url):
    params = {
        "status": "all",
        "results": 100
    }

    encoded_params = urlencode(params)
    separator = "&" if "?" in url else "?"

    return url + separator + encoded_params


def create_db(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    schema_path = Path(__file__).resolve().parent.parent / "schema.sql"

    cur.executescript(schema_path.read_text(encoding="utf-8"))

    


subject_with_server_error = (
    "Freelancer Scraper Report (Server Error Encountered)"
)
subject_with_block = (
    "Freelancer Scraper Report (Probably Got Blocked)"
)
subject_with_layout_change = (
    "Freelancer Scraper Report (Layout Has Changed)"
)
subject = "Freelancer Scraper Report (Success)"

# Not working with me for some reason (I think my problem is with Gmail auth)
# FIXME: I'll fix it later... maybe
# UPDATE: I still have no idea if this actually works or not
def mail_admin(
    is_html_change=False,
    is_server_error=False,
    is_blocked=False,
    response=None
):
    now = dt.datetime.now()

    # Determine email subject
    if is_html_change:
        s = subject_with_layout_change
    elif is_blocked:
        s = subject_with_block
    elif is_server_error:
        s = subject_with_server_error
    else:
        s = subject

    s += f" - {now.date().isoformat()}"

    # Build response information
    response_info = ""

    if response is not None:
        response_source = html.escape(response.text[:5000])

        response_info = f"""
        <div style="margin-top: 25px;">
            <h3 style="color: #24292f;">
                Response Information
            </h3>

            <table style="width: 100%; border-collapse: collapse;
                          font-size: 14px;">
                <tr>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;
                               color: #777;">
                        HTTP Status
                    </td>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;
                               font-weight: bold;">
                        {response.status_code}
                    </td>
                </tr>

                <tr>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;
                               color: #777;">
                        URL
                    </td>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;
                               word-break: break-all;">
                        {html.escape(str(response.url))}
                    </td>
                </tr>

                <tr>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;
                               color: #777;">
                        Response Size
                    </td>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;">
                        {len(response.content):,} bytes
                    </td>
                </tr>
            </table>

            <h3 style="margin-top: 25px; color: #24292f;">
                Response HTML Source
            </h3>

            <p style="font-size: 12px; color: #777;">
                Showing the first 5,000 characters.
            </p>

            <pre style="
                background-color: #1e1e1e;
                color: #d4d4d4;
                padding: 16px;
                border-radius: 6px;
                font-family: monospace;
                font-size: 12px;
                line-height: 1.5;
                white-space: pre-wrap;
                word-break: break-all;
                overflow-wrap: anywhere;
            ">{response_source}</pre>
        </div>
        """

    else:
        response_info = """
        <p style="color: #777;">
            No HTTP response information is available.
        </p>
        """

    # Build HTML email
    contents = f"""
    <html>
    <body style="
        margin: 0;
        padding: 20px;
        background-color: #f4f5f7;
        font-family: Arial, Helvetica, sans-serif;
        color: #333;
    ">

    <div style="
        max-width: 700px;
        margin: auto;
        background: white;
        border: 1px solid #e1e4e8;
        border-radius: 8px;
        overflow: hidden;
    ">

        <div style="
            background-color: #24292f;
            color: white;
            padding: 24px;
        ">
            <h2 style="margin: 0;">
                Freelancer Scraper
            </h2>

            <p style="margin: 8px 0 0; color: #b9c0c8;
                      font-size: 13px;">
                Automated Execution Report
            </p>
        </div>

        <div style="padding: 24px;">

            <h3 style="margin-top: 0; color: #24292f;">
                Execution Summary
            </h3>

            <div style="
                background: #f6f8fa;
                border-left: 4px solid #5865a0;
                padding: 14px;
                border-radius: 4px;
            ">
                <strong>{html.escape(s)}</strong>
            </div>

            <table style="
                width: 100%;
                margin-top: 18px;
                border-collapse: collapse;
                font-size: 14px;
            ">
                <tr>
                    <td style="padding: 10px; color: #777;
                               border-bottom: 1px solid #eee;">
                        Date
                    </td>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;">
                        {now.strftime("%Y-%m-%d")}
                    </td>
                </tr>

                <tr>
                    <td style="padding: 10px; color: #777;
                               border-bottom: 1px solid #eee;">
                        Time
                    </td>
                    <td style="padding: 10px;
                               border-bottom: 1px solid #eee;">
                        {now.strftime("%H:%M:%S")}
                    </td>
                </tr>
            </table>

            {response_info}

        </div>

        <div style="
            background-color: #f6f8fa;
            border-top: 1px solid #e1e4e8;
            padding: 18px;
            text-align: center;
            color: #777;
            font-size: 12px;
        ">
            Automatically generated by Freelancer Scraper.
            <br>
            No reply is necessary.
        </div>

    </div>

    </body>
    </html>
    """

    # Load email credentials
    username = os.getenv("GMAIL_USERNAME")
    password = os.getenv("GMAIL_PASSWORD")
    admin = os.getenv("ADMIN_GMAIL_USERNAME")

    if not all([username, password, admin]):
        print("ERROR: Missing email environment variables.")
        return False

    yag = None

    try:
        yag = yagmail.SMTP(
            user=username,
            password=password.strip().replace(" ", ""), # type: ignore
            host="smtp.gmail.com",
            port=587,
            smtp_ssl=False,
            smtp_starttls=True
        )
        yag.send(
            to=admin,
            subject=s,
            contents=contents
        )

        print("Admin email sent successfully.")
        return True

    except (smtplib.SMTPException, OSError) as e:
        print(f"ERROR: Could not send admin email: {e}")
        return False

    except Exception as e:
        print(f"UNEXPECTED EMAIL ERROR: {type(e).__name__}: {e}")
        return False

    finally:
        if yag is not None:
            yag.close()
# mail_admin()