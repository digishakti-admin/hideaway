from flask import Blueprint, render_template, request, jsonify, redirect, url_for, current_app, send_from_directory, session
from flask_login import current_user
from ..models import db, VisitLog, SiteConfig, PushSubscriber, Drop, Response
from datetime import datetime
import os
import uuid

public_bp = Blueprint('public', __name__)

def log_visit(path, event=None):
    log = VisitLog(
        path=path,
        ip=request.headers.get('CF-Connecting-IP', request.remote_addr),
        user_agent=request.headers.get('User-Agent', ''),
        event=event
    )
    db.session.add(log)
    db.session.commit()

def is_authenticated():
    return session.get('authenticated') == True

@public_bp.route('/')
def index():
    passcode_set = SiteConfig.get('passcode_set', 'false')
    if passcode_set == 'false':
        return render_template('create_passcode.html')
    if not is_authenticated():
        return render_template('login.html')
    mode = SiteConfig.get('site_mode', 'countdown')
    target_date = SiteConfig.get('target_date', '')
    recent_drops = Drop.query.filter_by(is_published=True).order_by(Drop.created_at.desc()).limit(3).all()
    recent_drops.reverse()
    return render_template('index.html', mode=mode, target_date=target_date, recent_drops=recent_drops)

@public_bp.route('/create-passcode', methods=['POST'])
def create_passcode():
    if SiteConfig.get('passcode_set', 'false') == 'true':
        return redirect(url_for('public.index'))
    data = request.get_json()
    code = data.get('code', '').strip()
    if len(code) < 3:
        return jsonify({'success': False, 'error': 'Too short'}), 400
    SiteConfig.set('access_code', code)
    SiteConfig.set('passcode_set', 'true')
    session['authenticated'] = True
    log_visit('/create-passcode', event='passcode_created')
    return jsonify({'success': True})

@public_bp.route('/login', methods=['POST'])
def login():
    # Lightweight brute-force protection.
    max_attempts = 5
    lockout_seconds = 300

    now = datetime.utcnow()
    locked_until = session.get('login_locked_until')

    if locked_until:
        try:
            locked_until_dt = datetime.fromisoformat(locked_until)

            if now < locked_until_dt:
                remaining = max(1, int((locked_until_dt - now).total_seconds()))
                return jsonify({
                    'success': False,
                    'error': 'too_many_attempts',
                    'retry_after': remaining
                }), 429

            session.pop('login_locked_until', None)
            session.pop('login_attempts', None)

        except (TypeError, ValueError):
            session.pop('login_locked_until', None)
            session.pop('login_attempts', None)

    data = request.get_json(silent=True) or {}
    code = data.get('code', '').strip()
    correct = SiteConfig.get('access_code', '')

    if code == correct:
        session['authenticated'] = True
        session.pop('login_attempts', None)
        session.pop('login_locked_until', None)

        log_visit('/login', event='login_success')
        return jsonify({'success': True})

    attempts = session.get('login_attempts', 0) + 1
    session['login_attempts'] = attempts

    log_visit('/login', event='login_failed')

    if attempts >= max_attempts:
        from datetime import timedelta

        locked_until_dt = now + timedelta(seconds=lockout_seconds)
        session['login_locked_until'] = locked_until_dt.isoformat()

        return jsonify({
            'success': False,
            'error': 'too_many_attempts',
            'retry_after': lockout_seconds
        }), 429

    return jsonify({
        'success': False,
        'error': 'invalid_code',
        'attempts_remaining': max_attempts - attempts
    }), 401

@public_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('public.index'))

@public_bp.route('/story')
def story():
    if not is_authenticated():
        return redirect(url_for('public.index'))
    log_visit('/story')
    drops = Drop.query.filter_by(is_published=True).order_by(Drop.created_at).all()
    return render_template('story.html', drops=drops)

@public_bp.route('/story/<int:drop_id>/respond', methods=['POST'])
def respond(drop_id):
    if not is_authenticated():
        return redirect(url_for('public.index'))
    drop = Drop.query.get_or_404(drop_id)
    if not drop.is_published:
        return redirect(url_for('public.story'))

    response_text = request.form.get('response_text', '').strip()
    image = request.files.get('image')
    media_filename = None
    media_type = None

    if image and image.filename:
        ext = image.filename.rsplit('.', 1)[-1].lower()
        if ext in {'png', 'jpg', 'jpeg', 'webp'}:
            media_filename = f"{uuid.uuid4().hex}.{ext}"
            upload_folder = os.path.join(current_app.root_path, '..', 'uploads')
            os.makedirs(upload_folder, exist_ok=True)
            image.save(os.path.join(upload_folder, media_filename))
            media_type = 'image'

    if response_text or media_filename:
        r = Response(
            drop_id=drop_id,
            response_text=response_text or None,
            media_filename=media_filename,
            media_type=media_type,
            submitted_at=datetime.utcnow()
        )
        db.session.add(r)
        db.session.commit()
        log_visit(f'/story/{drop_id}/respond', event='response_submitted')

    return redirect(url_for('public.story') + f'#drop-{drop_id}')

@public_bp.route('/uploads/<path:filename>')
def private_upload(filename):
    # Allow either the PWA user or a logged-in administrator.
    if not is_authenticated() and not current_user.is_authenticated:
        return redirect(url_for('public.index'))

    upload_folder = os.path.abspath(
        os.path.join(current_app.root_path, '..', 'uploads')
    )
    return send_from_directory(upload_folder, filename)


@public_bp.route('/vera')
def vera():
    if not is_authenticated():
        return redirect(url_for('public.index'))
    log_visit('/vera', event='vera_open')
    return render_template('vera/interface.html')

@public_bp.route('/sw.js')
def service_worker():
    return send_from_directory(current_app.static_folder, 'sw.js',
                               mimetype='application/javascript')

@public_bp.route('/manifest.json')
def manifest():
    return send_from_directory(current_app.static_folder, 'manifest.json',
                               mimetype='application/json')

@public_bp.route('/subscribe', methods=['POST'])
def subscribe():
    data = request.get_json()
    endpoint = data.get('endpoint')
    keys = data.get('keys', {})
    existing = PushSubscriber.query.filter_by(endpoint=endpoint).first()
    if existing:
        existing.last_seen = datetime.utcnow()
        db.session.commit()
        return jsonify({'status': 'already_subscribed'})
    sub = PushSubscriber(
        endpoint=endpoint,
        p256dh=keys.get('p256dh', ''),
        auth=keys.get('auth', '')
    )
    db.session.add(sub)
    db.session.commit()
    log_visit('/subscribe', event='push_subscribed')
    return jsonify({'status': 'subscribed'})
