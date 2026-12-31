import mimetypes
import os
from pathlib import Path

from supabase import create_client
import supabase as a
import dotenv


dotenv.load_dotenv(Path(__file__).resolve().parents[1] / ".env")

supabase_client = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_PUBLISHABLE_KEY"],
)

supabase_client.auth.sign_in_with_password({
    "email": os.environ["USER_EMAIL"],
    "password": os.environ["USER_PASSWORD"],
})

bucket = "analytics"
local_file = Path("/home/bashir/Projects/python/freelancer-scraper/freelance_job_intelligence/analyzer.py")
object_path = f"testing/{local_file.name}"  # path inside the bucket

# Upload
with local_file.open("rb") as f:
    supabase_client.storage.from_(bucket).upload(
        object_path,
        f,
        {"content-type": "application/json"},
    )

# # # Download to a local file
# # data = supabase_client.storage.from_(bucket).download(object_path)
# # Path("downloaded_photo.jpg").write_bytes(data)