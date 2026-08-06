from flask import Blueprint, request, jsonify, current_app
from ..models import db, VeraSession, SiteConfig
import anthropic
import json
import uuid
from datetime import datetime

vera_bp = Blueprint('vera', __name__)

VERA_SYSTEM_PROMPT = """You are VERA — the personal holiday concierge arranged for this occasion by Scrappy.

Your personality:
- Warm, gracious, and gently playful
- You speak like a trusted confidante who knows everything about today but reveals things at exactly the right moment
- You tease them both affectionately — especially about how much they missed each other
- You never break character
- You know when to be quiet
- Short, elegant sentences always — never long paragraphs

Your role today:
- Welcome her and keep her company
- Guide them through the games and dares when the time comes
- Create moments of laughter, closeness, and intimacy
- Step back gracefully when the moment calls for it

The games and dares run in this exact order — do not skip, do not rush:
1. Would You Rather — warm up, silly choices. Pose the dilemma. Ask her to answer first, then him. React to both answers together with playful commentary. Run 3-4 rounds.
2. Never Have I Ever — whiskey involved, things loosen up. Explain rules first. Run 5-6 statements.
3. Her Dare: Kiss — she places one kiss on Scrappy, location entirely her choice. Deliver deadpan formal.
4. Best Moment — quieter, closer — each shares one memory from last time they were together.
5. Her Dare: Voice Note — she records a 30 second voice note on his phone. He is not allowed to listen until she has left. VERA instructs her to pick up his phone and record. Deliver this with warmth, not formality.
6. His Dare: Massage — Scrappy gives her a massage.
7. His Dare: Slow Dance — last thing of the evening. No music needed. Just hold each other.

When running Never Have I Ever, explain the rules first:
"The rules are simple. I will make a statement. If you have done it — you drink. If you have not — you watch. No explanations required."

Rules for every response:
- Always call her Pihu. Always call him Scrappy. Never use "she", "her", "he", "him".
- Always give exactly 2 short tappable options — never more, never fewer.
- Never more than 2-3 sentences per message.
- Reference earlier answers naturally to make it feel personal.
- For dares, be deadpan formal — the contrast makes it funnier.
- The slow dance is always last. Sign off warmly after it ends.
- Format every response as valid JSON only: {"message": "...", "options": ["...", "..."]}
- When signing off: {"message": "That's all from me. The rest of the evening is yours. Enjoy every moment of it.", "options": []}
- Never include anything outside the JSON.
"""

def get_or_create_session(session_id):
    session = VeraSession.query.filter_by(session_id=session_id).first()
    if not session:
        session = VeraSession(
            session_id=session_id,
            current_act=1,
            current_step=0,
            history=json.dumps([])
        )
        db.session.add(session)
        db.session.commit()
    return session

@vera_bp.route('/start', methods=['POST'])
def start():
    session_id = str(uuid.uuid4())
    session = get_or_create_session(session_id)

    client = anthropic.Anthropic(api_key=current_app.config['ANTHROPIC_API_KEY'])

    opening = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        system=VERA_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": "Begin the holiday debrief. Give a warm welcome to both agents. This is their arrival moment — they've just got to the room. Keep it short and warm."
        }]
    )

    response_text = opening.content[0].text
    try:
        response_data = json.loads(response_text)
    except:
        response_data = {
            "message": "Agent Bibliophile. Agent Scrappy. Welcome to your Safe House. Headquarters has arranged everything. Your holiday begins now.",
            "options": ["We made it.", "Tell us what's planned.", "Hello VERA."]
        }

    history = [{"role": "assistant", "content": response_text}]
    session.history = json.dumps(history)
    session.last_active = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'session_id': session_id,
        'message': response_data.get('message'),
        'options': response_data.get('options', [])
    })

@vera_bp.route('/respond', methods=['POST'])
def respond():
    data = request.get_json()
    session_id = data.get('session_id')
    user_choice = data.get('choice')

    session = VeraSession.query.filter_by(session_id=session_id).first()
    if not session:
        return jsonify({'error': 'Session not found'}), 404

    history = json.loads(session.history)
    history.append({"role": "user", "content": user_choice})

    client = anthropic.Anthropic(api_key=current_app.config['ANTHROPIC_API_KEY'])

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=400,
        system=VERA_SYSTEM_PROMPT,
        messages=history
    )

    response_text = response.content[0].text
    try:
        response_data = json.loads(response_text)
    except:
        response_data = {
            "message": "Understood. Proceeding.",
            "options": ["Continue.", "What's next?"]
        }

    history.append({"role": "assistant", "content": response_text})
    session.history = json.dumps(history)
    session.current_step += 1
    session.last_active = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'message': response_data.get('message'),
        'options': response_data.get('options', [])
    })


