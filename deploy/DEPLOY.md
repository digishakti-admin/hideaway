# Safe House — Deployment Guide

## 1. Copy project to server

```bash
scp -r /path/to/safehouse admin@your-server:/opt/digishakti/safehouse
```

Or clone directly on server:
```bash
cd /opt/digishakti
# copy files here
```

## 2. Create virtual environment and install deps

```bash
cd /opt/digishakti/safehouse
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. Generate VAPID keys

```bash
source venv/bin/activate
python3 -c "
from py_vapid import Vapid
v = Vapid()
v.generate_keys()
print('PRIVATE:', v.private_key.decode())
print('PUBLIC:', v.public_key.decode())
"
```

Copy the output into gunicorn.env:
```
VAPID_PRIVATE_KEY=<private key output>
VAPID_PUBLIC_KEY=<public key output>
```

## 4. Edit gunicorn.env

```bash
nano /opt/digishakti/safehouse/gunicorn.env
```

Fill in:
- SECRET_KEY — generate with: `python3 -c "import secrets; print(secrets.token_hex(32))"`
- ADMIN_PASSWORD — strong password
- VAPID keys from step 3
- ANTHROPIC_API_KEY — your key

## 5. Initialise database

```bash
cd /opt/digishakti/safehouse
source venv/bin/activate
python3 run.py
# Should print "Admin user 'scrappy' created." and "Database initialised."
# Ctrl+C after
```

## 6. Enable systemd service

The existing superadmin-gunicorn@.service template already handles this.

```bash
sudo systemctl enable superadmin-gunicorn@safehouse
sudo systemctl start superadmin-gunicorn@safehouse
sudo systemctl status superadmin-gunicorn@safehouse
```

Check it's running on port 8084:
```bash
ss -tlnp | grep 8084
```

## 7. Nginx config

```bash
sudo cp /opt/digishakti/safehouse/deploy/nginx-safehouse.conf /etc/nginx/conf.d/safehouse.conf
sudo nginx -t
sudo systemctl reload nginx
```

## 8. Add to Cloudflare tunnel

Edit your tunnel config:
```bash
nano /home/admin/.cloudflared/config.yml
```

Add before the catch-all line:
```yaml
  - hostname: safehouse.dsvmstest.in
    service: http://localhost:80
```

Restart tunnel:
```bash
sudo systemctl restart cloudflared
```

## 9. Add DNS record in Cloudflare dashboard

- Type: CNAME
- Name: safehouse
- Target: your-tunnel-id.cfargotunnel.com
- Proxied: Yes

## 10. Generate PWA icons

You need two PNG icons. Create them from any square image:
```bash
# Install ImageMagick if needed
sudo dnf install imagemagick -y

# Create placeholder icons (replace with real ones)
convert -size 192x192 xc:'#0f0c08' \
  -fill '#b8942a' -font DejaVu-Sans -pointsize 48 \
  -gravity center -annotate 0 'SH' \
  /opt/digishakti/safehouse/static/icons/icon-192.png

convert -size 512x512 xc:'#0f0c08' \
  -fill '#b8942a' -font DejaVu-Sans -pointsize 128 \
  -gravity center -annotate 0 'SH' \
  /opt/digishakti/safehouse/static/icons/icon-512.png
```

## 11. Verify

Visit https://safehouse.dsvmstest.in — should show countdown page.
Visit https://safehouse.dsvmstest.in/admin — should show login.

---

## Day-of checklist

1. Admin panel → set site_mode to `experience`
2. Set target_date to the actual meetup datetime
3. Confirm access code is set (default: CHAPTER-TWO)
4. Send push notification welcoming her to the holiday
5. She opens site → enters access code → experience unlocks
6. Open VERA on her phone — session starts
7. Note the session ID from the URL or ask her to read it
8. Use admin panel to trigger VERA moments at the right time

---

## Updating VERA script

VERA's behaviour is controlled entirely by the system prompt in:
`/opt/digishakti/safehouse/app/routes/vera.py`

Edit `VERA_SYSTEM_PROMPT` — no restart needed if you reload:
```bash
sudo systemctl restart superadmin-gunicorn@safehouse
```
