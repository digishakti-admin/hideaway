"""
Migration script — imports drops and responses from PythonAnywhere export.
Usage: python3 migrate.py export.json [uploads_folder]

Place export.json in /opt/digishakti/safehouse/
Place uploaded images in /opt/digishakti/safehouse/old_uploads/ (optional)
"""
import json
import sys
import os
import shutil
from run import app, init_db
from app.models import db, Drop, Response
from datetime import datetime

def parse_dt(val):
    if not val:
        return datetime.utcnow()
    for fmt in ('%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S'):
        try:
            return datetime.strptime(val[:26], fmt)
        except:
            continue
    return datetime.utcnow()

def migrate(export_path, uploads_src=None):
    with open(export_path) as f:
        data = json.load(f)

    drops = data.get('drops', [])
    responses = data.get('responses', [])

    with app.app_context():
        db.create_all()

        # ID mapping: old id -> new id
        id_map = {}

        for d in drops:
            existing = Drop.query.filter_by(
                title=d['title'],
                week_number=d['week_number']
            ).first()

            if existing:
                print(f"  SKIP (exists): {d['title']}")
                id_map[d['id']] = existing.id
                continue

            new_drop = Drop(
                week_number=d['week_number'],
                title=d['title'],
                subtitle=d.get('subtitle', ''),
                body_html=d.get('body_html', ''),
                is_published=bool(d.get('is_published', 1)),
                created_at=parse_dt(d.get('created_at')),
                updated_at=parse_dt(d.get('updated_at'))
            )
            db.session.add(new_drop)
            db.session.flush()
            id_map[d['id']] = new_drop.id
            print(f"  IMPORTED drop: {d['title']}")

        db.session.commit()

        # Upload folder for new site
        upload_dest = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'static', 'uploads'
        )
        os.makedirs(upload_dest, exist_ok=True)

        for r in responses:
            old_drop_id = r['drop_id']
            new_drop_id = id_map.get(old_drop_id)
            if not new_drop_id:
                print(f"  SKIP response: no matching drop for old id {old_drop_id}")
                continue

            # Copy image if exists
            media_filename = r.get('media_filename')
            if media_filename and uploads_src:
                src = os.path.join(uploads_src, media_filename)
                dst = os.path.join(upload_dest, media_filename)
                if os.path.exists(src) and not os.path.exists(dst):
                    shutil.copy2(src, dst)
                    print(f"  COPIED image: {media_filename}")

            existing_r = Response.query.filter_by(
                drop_id=new_drop_id,
                submitted_at=parse_dt(r.get('submitted_at'))
            ).first()

            if existing_r:
                print(f"  SKIP response (exists) for drop {new_drop_id}")
                continue

            new_r = Response(
                drop_id=new_drop_id,
                response_text=r.get('response_text'),
                media_filename=media_filename,
                media_type=r.get('media_type'),
                submitted_at=parse_dt(r.get('submitted_at'))
            )
            db.session.add(new_r)
            print(f"  IMPORTED response for drop: {new_drop_id}")

        db.session.commit()
        print(f"\nMigration complete. {len(drops)} drops, {len(responses)} responses processed.")

if __name__ == '__main__':
    export_path = sys.argv[1] if len(sys.argv) > 1 else 'export.json'
    uploads_src = sys.argv[2] if len(sys.argv) > 2 else None
    migrate(export_path, uploads_src)
