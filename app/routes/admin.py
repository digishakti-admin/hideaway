from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, login_user, logout_user
from werkzeug.security import check_password_hash
from ..models import db, Admin, Drop, Response, VisitLog, SiteConfig, PushSubscriber
from datetime import datetime, timedelta

admin_bp = Blueprint('admin', __name__)

@admin_bp.after_request
def no_cache(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    return response

@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            return redirect(url_for('admin.dashboard'))
        flash('Invalid credentials')
    return render_template('admin/login.html')

@admin_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('admin.login'))

@admin_bp.route('/')
@login_required
def dashboard():
    visit_count = VisitLog.query.count()
    subscriber_count = PushSubscriber.query.count()
    drop_count = Drop.query.count()
    recent_logs = VisitLog.query.order_by(VisitLog.timestamp.desc()).limit(20).all()
    site_mode = SiteConfig.get('site_mode', 'countdown')
    target_date = SiteConfig.get('target_date', '')
    return render_template('admin/dashboard.html',
                           visit_count=visit_count,
                           subscriber_count=subscriber_count,
                           drop_count=drop_count,
                           recent_logs=recent_logs,
                           site_mode=site_mode,
                           target_date=target_date)

@admin_bp.route('/drops')
@login_required
def drops():
    all_drops = Drop.query.order_by(Drop.created_at).all()
    return render_template('admin/drops.html', drops=all_drops)

@admin_bp.route('/drops/new', methods=['GET', 'POST'])
@login_required
def new_drop():
    if request.method == 'POST':
        d = Drop(
            week_number=int(request.form.get('week_number', 1)),
            title=request.form.get('title'),
            subtitle=request.form.get('subtitle', ''),
            body_html=request.form.get('body_html', ''),
            is_published=request.form.get('is_published') == 'true'
        )
        db.session.add(d)
        db.session.commit()
        return redirect(url_for('admin.drops'))
    # Auto increment week number
    last_drop = Drop.query.order_by(Drop.week_number.desc()).first()
    next_week = (last_drop.week_number + 1) if last_drop else 1
    return render_template('admin/drop_form.html', drop=None, next_week=next_week)

@admin_bp.route('/drops/<int:did>/edit', methods=['GET', 'POST'])
@login_required
def edit_drop(did):
    d = Drop.query.get_or_404(did)
    if request.method == 'POST':
        d.week_number = int(request.form.get('week_number', 1))
        d.title = request.form.get('title')
        d.subtitle = request.form.get('subtitle', '')
        d.body_html = request.form.get('body_html', '')
        d.is_published = request.form.get('is_published') == 'true'
        d.updated_at = datetime.utcnow()
        db.session.commit()
        return redirect(url_for('admin.drops'))
    return render_template('admin/drop_form.html', drop=d, next_week=d.week_number)

@admin_bp.route('/drops/<int:did>/publish', methods=['POST'])
@login_required
def publish_drop(did):
    d = Drop.query.get_or_404(did)
    d.is_published = True
    db.session.commit()
    return jsonify({'success': True})

@admin_bp.route('/drops/<int:did>/delete', methods=['POST'])
@login_required
def delete_drop(did):
    d = Drop.query.get_or_404(did)
    # Delete responses too
    Response.query.filter_by(drop_id=did).delete()
    db.session.delete(d)
    db.session.commit()
    return jsonify({'success': True})

@admin_bp.route('/drops/<int:did>/responses')
@login_required
def drop_responses(did):
    from flask import make_response
    d = Drop.query.get_or_404(did)
    resp = make_response(render_template('admin/drop_responses.html', drop=d))
    resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    resp.headers['Pragma'] = 'no-cache'
    return resp

@admin_bp.route('/config', methods=['POST'])
@login_required
def update_config():
    data = request.get_json()
    for key, value in data.items():
        SiteConfig.set(key, value)
    db.session.commit()
    return jsonify({'success': True})

from sqlalchemy import func

@admin_bp.route('/logs')
@login_required
def logs():
    page = request.args.get('page', 1, type=int)
    logs = VisitLog.query.order_by(VisitLog.timestamp.desc()).paginate(
        page=page, per_page=50)

    # Stats
    total = VisitLog.query.count()
    logins = VisitLog.query.filter(VisitLog.event == 'login_success').count()
    responses = VisitLog.query.filter(VisitLog.event == 'response_submitted').count()

    # Find most common IP
    ip_counts = db.session.query(
        VisitLog.ip, func.count(VisitLog.ip).label('cnt')
    ).group_by(VisitLog.ip).order_by(func.count(VisitLog.ip).desc()).all()

    unique_ips = len([r for r in ip_counts if r.ip])
    common_ip = ip_counts[0].ip if ip_counts else None

    return render_template('admin/logs.html',
                           logs=logs,
                           total=total,
                           logins=logins,
                           responses=responses,
                           unique_ips=unique_ips,
                           common_ip=common_ip,
                           timedelta=timedelta)

@admin_bp.route('/responses/<int:rid>/delete', methods=['POST'])
@login_required
def delete_response(rid):
    r = Response.query.get_or_404(rid)
    drop_id = r.drop_id
    db.session.delete(r)
    db.session.commit()
    return jsonify({'success': True, 'drop_id': drop_id})


@admin_bp.route('/logs/clear', methods=['POST'])
@login_required
def clear_logs():
    VisitLog.query.delete()
    db.session.commit()
    return jsonify({'success': True})
