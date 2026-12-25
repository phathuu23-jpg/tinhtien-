# Tien Ich Viet

Chay may:
  pip install -r requirements.txt
  ADMIN_PASSWORD=matkhau-dai python app.py
  Mo http://127.0.0.1:5000 va /admin

Render:
  Build: pip install -r requirements.txt
  Start: gunicorn app:app
  Env: ADMIN_PASSWORD, SECRET_KEY (chuoi ngau nhien), DATABASE_URL (Postgres)
  Khong co DATABASE_URL thi dung SQLite, du lieu mat khi Render deploy lai.
