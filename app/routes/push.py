from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required
from ..models import db, PushSubscriber
from pywebpush import webpush, WebPushException
import json

push_bp = Blueprint('push', __name__)

def send_push(subscriber, title, body, url='/'):
    try:
        webpush(
            subscription_info={
                "endpoint": subscriber.endpoint,
                "keys": {
                    "p256dh": subscriber.p256dh,
                    "auth": subscriber.auth
                }
            },
            data=json.dumps({
                "title": title,
                "body": body,
                "url": url
            }),
            vapid_private_key=current_app.config['VAPID_PRIVATE_KEY'],
            vapid_claims={
                "sub": f"mailto:{current_app.config['VAPID_CLAIMS_EMAIL']}"
            }
        )
        return True
    except WebPushException as e:
        if e.response and e.response.status_code == 410:
            # Subscription expired — remove it
            db.session.delete(subscriber)
            db.session.commit()
        return False

@push_bp.route('/send', methods=['POST'])
@login_required
def send_notification():
    data = request.get_json()
    title = data.get('title', 'Safe House')
    body = data.get('body', 'A new transmission awaits.')
    url = data.get('url', '/transmissions')

    subscribers = PushSubscriber.query.all()
    if not subscribers:
        return jsonify({'success': False, 'error': 'No subscribers'}), 400

    results = []
    for sub in subscribers:
        success = send_push(sub, title, body, url)
        results.append({'endpoint': sub.endpoint[:30], 'success': success})

    return jsonify({'success': True, 'results': results})

@push_bp.route('/vapid-public-key')
def vapid_public_key():
    return jsonify({'publicKey': current_app.config['VAPID_PUBLIC_KEY']})
