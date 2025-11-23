from flask import Flask, render_template, redirect, url_for, request, jsonify, flash
from flask_cors import CORS
from flask_login import LoginManager, login_required, current_user, logout_user, login_user
from flask_wtf import CSRFProtect
from flask_wtf.csrf import generate_csrf
from models import User, db
from datetime import datetime
import itertools
import threading
from admin import init_admin

app = Flask(__name__)
CORS(app)

app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
init_admin(app)

# Security-related cookie settings
app.config['SESSION_COOKIE_HTTPONLY'] = True
# In production set to True and serve over HTTPS
app.config['SESSION_COOKIE_SECURE'] = False
app.config['REMEMBER_COOKIE_HTTPONLY'] = True

csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

with app.app_context():
    db.create_all()

# In-memory message store (ephemeral)
message_id_counter = itertools.count(1)
messages_store = []
messages_lock = threading.Lock()


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.context_processor
def inject_csrf_token():
    return dict(csrf_token=generate_csrf)


@app.route('/')
@login_required
def homepage():
    return render_template('chat.html', user=current_user)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('homepage'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if not username or not password:
            flash('Please provide username and password', 'danger')
            return render_template('register.html')
        existing = User.query.filter_by(username=username).first()
        if existing:
            flash('Username already taken', 'warning')
            return render_template('register.html')
        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for('homepage'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('homepage'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('homepage'))
        flash('Invalid username or password', 'danger')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/messages', methods=['GET'])
@login_required
def get_messages():
    limit = int(request.args.get('limit', 100))
    with messages_lock:
        items = messages_store[-limit:]
        # return a copy to avoid mutation during serialization
        data = [dict(i) for i in items]
    return jsonify(data)


@app.route('/messages', methods=['POST'])
@login_required
def post_message():
    # Support form-encoded (from jQuery) or JSON
    content = None
    if request.form and 'content' in request.form:
        content = request.form.get('content')
    elif request.is_json and request.json:
        content = request.json.get('content')
    if not content:
        return jsonify({'error': 'Empty message'}), 400

    with messages_lock:
        mid = next(message_id_counter)
        m = {
            'id': mid,
            'username': current_user.username,
            'content': content,
            'timestamp': datetime.utcnow().isoformat()
        }
        messages_store.append(m)

    return jsonify({'ok': True, 'id': m['id'], 'timestamp': m['timestamp']})


if __name__ == '__main__':
    app.run(debug=True)
