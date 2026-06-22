from flask import Flask, render_template, request, redirect, url_for, flash, session, make_response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from functools import wraps
import csv
import io

app = Flask(__name__)
app.config['SECRET_KEY'] = 'plant-care-secret-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///plants.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = '🔒 Войдите в аккаунт'


# ==============================
# МОДЕЛИ
# ==============================

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    avatar = db.Column(db.String(20), default='🌱')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plants = db.relationship('Plant', backref='owner', lazy=True)
    events = db.relationship('Event', backref='owner', lazy=True)
    wishes = db.relationship('Wish', backref='owner', lazy=True)
    expenses = db.relationship('Expense', backref='owner', lazy=True)


class Plant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    species = db.Column(db.String(120), default='')
    family = db.Column(db.String(80), default='')
    location = db.Column(db.String(80), default='')
    status = db.Column(db.String(30), default='healthy')
    size = db.Column(db.String(30), default='')
    image = db.Column(db.String(500), default='')
    notes = db.Column(db.Text, default='')
    planted_at = db.Column(db.Date, default=date.today)
    water_interval = db.Column(db.Integer, default=3)
    feed_interval = db.Column(db.Integer, default=14)
    spray_interval = db.Column(db.Integer, default=2)
    last_watered = db.Column(db.Date)
    last_fed = db.Column(db.Date)
    last_sprayed = db.Column(db.Date)
    parent_id = db.Column(db.Integer, db.ForeignKey('plant.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    events = db.relationship('Event', backref='plant', lazy=True)
    children = db.relationship('Plant', backref=db.backref('parent', remote_side='Plant.id'), lazy=True)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    plant_id = db.Column(db.Integer, db.ForeignKey('plant.id'), nullable=False)
    event_type = db.Column(db.String(30), nullable=False)
    comment = db.Column(db.Text, default='')
    image = db.Column(db.String(500), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Wish(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    notes = db.Column(db.Text, default='')
    priority = db.Column(db.String(20), default='medium')
    bought = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ==============================
# АВТОРИЗАЦИЯ
# ==============================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        confirm = request.form['confirm']
        if len(username) < 3:
            flash('Имя слишком короткое')
            return redirect(url_for('register'))
        if password != confirm:
            flash('Пароли не совпадают')
            return redirect(url_for('register'))
        if User.query.filter_by(username=username).first():
            flash('Такой пользователь уже есть')
            return redirect(url_for('register'))
        user = User(username=username, email=email, password=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash('✅ Регистрация успешна!')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash(f'🌿 Привет, {user.username}!')
            return redirect(url_for('index'))
        flash('Неверный логин или пароль')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/profile')
@login_required
def profile():
    plants = Plant.query.filter_by(user_id=current_user.id)\
        .order_by(Plant.created_at.desc()).all()
    
    events = Event.query.filter_by(user_id=current_user.id)\
        .order_by(Event.created_at.desc()).limit(20).all()
    
    plant_count = len(plants)
    event_count = Event.query.filter_by(user_id=current_user.id).count()
    
    return render_template(
        'profile.html',
        plants=plants,
        events=events,
        plant_count=plant_count,
        event_count=event_count
    )


# ==============================
# ГЛАВНАЯ
# ==============================

@app.route('/')
def index():
    if current_user.is_authenticated:
        plants = Plant.query.filter_by(user_id=current_user.id).all()
        today = date.today()
        needs_water = []
        needs_feed = []
        for p in plants:
            if p.last_watered:
                next_water = p.last_watered + timedelta(days=p.water_interval)
                if next_water <= today:
                    needs_water.append(p)
            else:
                needs_water.append(p)
            if p.last_fed:
                next_feed = p.last_fed + timedelta(days=p.feed_interval)
                if next_feed <= today:
                    needs_feed.append(p)
        return render_template('index.html', plants=plants, needs_water=needs_water, needs_feed=needs_feed)
    return render_template('index.html', plants=[], needs_water=[], needs_feed=[])


# ==============================
# МОЙ САД
# ==============================

@app.route('/garden')
@login_required
def garden():
    status = request.args.get('status')
    location = request.args.get('location')
    family = request.args.get('family')

    query = Plant.query.filter_by(user_id=current_user.id)
    if status:
        query = query.filter_by(status=status)
    if location:
        query = query.filter_by(location=location)
    if family:
        query = query.filter_by(family=family)

    plants = query.order_by(Plant.name).all()

    locations = [l[0] for l in db.session.query(Plant.location).filter_by(user_id=current_user.id).distinct().all() if l[0]]
    families = [f[0] for f in db.session.query(Plant.family).filter_by(user_id=current_user.id).distinct().all() if f[0]]

    return render_template('garden.html', plants=plants, locations=locations, families=families,
                           current_status=status, current_location=location, current_family=family)


# ==============================
# КАРТОЧКА РАСТЕНИЯ
# ==============================

@app.route('/plant/<int:id>')
@login_required
def plant_detail(id):
    plant = Plant.query.get_or_404(id)
    if plant.user_id != current_user.id:
        flash('Нет доступа')
        return redirect(url_for('garden'))
    events = Event.query.filter_by(plant_id=id).order_by(Event.created_at.desc()).limit(20).all()
    children = Plant.query.filter_by(parent_id=id).all()
    today = date.today()
    next_water = None
    next_feed = None
    if plant.last_watered:
        next_water = plant.last_watered + timedelta(days=plant.water_interval)
    if plant.last_fed:
        next_feed = plant.last_fed + timedelta(days=plant.feed_interval)
    return render_template('plant_detail.html', plant=plant, events=events, children=children,
                           next_water=next_water, next_feed=next_feed, today=today)


@app.route('/plant/new', methods=['GET', 'POST'])
@login_required
def plant_new():
    if request.method == 'POST':
        plant = Plant(
            user_id=current_user.id,
            name=request.form['name'],
            species=request.form.get('species', ''),
            family=request.form.get('family', ''),
            location=request.form.get('location', ''),
            size=request.form.get('size', ''),
            image=request.form.get('image', ''),
            notes=request.form.get('notes', ''),
            water_interval=int(request.form.get('water_interval') or 3),
            feed_interval=int(request.form.get('feed_interval') or 14),
            spray_interval=int(request.form.get('spray_interval') or 2),
            parent_id=int(request.form['parent_id']) if request.form.get('parent_id') else None,
        )
        pd = request.form.get('planted_at')
        if pd:
            plant.planted_at = datetime.strptime(pd, '%Y-%m-%d').date()
        db.session.add(plant)
        db.session.commit()
        flash(f'🌱 «{plant.name}» добавлено в сад!')
        return redirect(url_for('garden'))
    parents = Plant.query.filter_by(user_id=current_user.id).all()
    return render_template('plant_form.html', plant=None, parents=parents)


@app.route('/plant/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def plant_edit(id):
    plant = Plant.query.get_or_404(id)
    if plant.user_id != current_user.id:
        flash('Нет доступа')
        return redirect(url_for('garden'))
    if request.method == 'POST':
        plant.name = request.form['name']
        plant.species = request.form.get('species', '')
        plant.family = request.form.get('family', '')
        plant.location = request.form.get('location', '')
        plant.status = request.form.get('status', 'healthy')
        plant.size = request.form.get('size', '')
        plant.image = request.form.get('image', '')
        plant.notes = request.form.get('notes', '')
        plant.water_interval = int(request.form.get('water_interval') or 3)
        plant.feed_interval = int(request.form.get('feed_interval') or 14)
        plant.spray_interval = int(request.form.get('spray_interval') or 2)
        plant.parent_id = int(request.form['parent_id']) if request.form.get('parent_id') else None
        pd = request.form.get('planted_at')
        if pd:
            plant.planted_at = datetime.strptime(pd, '%Y-%m-%d').date()
        db.session.commit()
        flash(f'✅ «{plant.name}» обновлено!')
        return redirect(url_for('plant_detail', id=id))
    parents = Plant.query.filter_by(user_id=current_user.id).filter(Plant.id != id).all()
    return render_template('plant_form.html', plant=plant, parents=parents)


@app.route('/plant/<int:id>/delete')
@login_required
def plant_delete(id):
    plant = Plant.query.get_or_404(id)
    if plant.user_id != current_user.id:
        flash('Нет доступа')
        return redirect(url_for('garden'))
    name = plant.name
    Event.query.filter_by(plant_id=id).delete()
    db.session.delete(plant)
    db.session.commit()
    flash(f'🗑 «{name}» удалено')
    return redirect(url_for('garden'))


# ==============================
# ДЕЙСТВИЯ (полив, подкормка и т.д.)
# ==============================

@app.route('/plant/<int:id>/action/<action>')
@login_required
def plant_action(id, action):
    plant = Plant.query.get_or_404(id)
    if plant.user_id != current_user.id:
        flash('Нет доступа')
        return redirect(url_for('garden'))

    today = date.today()
    labels = {'water': '💧 Полив', 'feed': '🧪 Подкормка', 'spray': '💦 Опрыскивание',
              'repot': '🪴 Пересадка', 'pest': '🐛 Обработка от вредителей', 'trim': '✂️ Обрезка'}

    if action == 'water':
        plant.last_watered = today
    elif action == 'feed':
        plant.last_fed = today
    elif action == 'spray':
        plant.last_sprayed = today

    event = Event(user_id=current_user.id, plant_id=id, event_type=action)
    db.session.add(event)
    db.session.commit()
    flash(f'{labels.get(action, action)} — {plant.name} ✅')
    return redirect(request.referrer or url_for('plant_detail', id=id))


# ==============================
# ЖУРНАЛ СОБЫТИЙ
# ==============================

@app.route('/journal')
@login_required
def journal():
    event_type = request.args.get('type')
    query = Event.query.filter_by(user_id=current_user.id)
    if event_type:
        query = query.filter_by(event_type=event_type)
    events = query.order_by(Event.created_at.desc()).all()
    return render_template('journal.html', events=events, current_type=event_type)


@app.route('/journal/add', methods=['POST'])
@login_required
def journal_add():
    plant_id = int(request.form['plant_id'])
    event_type = request.form['event_type']
    comment = request.form.get('comment', '')
    event = Event(user_id=current_user.id, plant_id=plant_id, event_type=event_type, comment=comment)
    db.session.add(event)
    db.session.commit()
    flash('✅ Событие добавлено')
    return redirect(url_for('journal'))


@app.route('/journal/export')
@login_required
def journal_export():
    events = Event.query.filter_by(user_id=current_user.id).order_by(Event.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Дата', 'Растение', 'Тип', 'Комментарий'])
    for e in events:
        writer.writerow([e.created_at.strftime('%d.%m.%Y %H:%M'), e.plant.name, e.event_type, e.comment])
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = 'attachment; filename=journal.csv'
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    return response


# ==============================
# ГРАФИК УХОДА
# ==============================

@app.route('/schedule')
@login_required
def schedule():
    plants = Plant.query.filter_by(user_id=current_user.id).all()
    today = date.today()
    schedule_data = []
    for p in plants:
        # Защита от None в интервалах
        water_int = p.water_interval or 3
        feed_int = p.feed_interval or 14
        spray_int = p.spray_interval or 2
        
        next_water = (p.last_watered + timedelta(days=water_int)) if p.last_watered else None
        next_feed = (p.last_fed + timedelta(days=feed_int)) if p.last_fed else None
        next_spray = (p.last_sprayed + timedelta(days=spray_int)) if p.last_sprayed else None
        
        schedule_data.append({
            'plant': p,
            'next_water': next_water,
            'next_feed': next_feed,
            'next_spray': next_spray,
            'water_overdue': next_water and next_water <= today,
            'feed_overdue': next_feed and next_feed <= today,
            'spray_overdue': next_spray and next_spray <= today,
        })
    schedule_data.sort(key=lambda x: (not x['water_overdue'], x['next_water'] or date(2099, 1, 1)))
    return render_template('schedule.html', schedule=schedule_data, today=today)


# ==============================
# ХОТЕЛКИ
# ==============================

@app.route('/wishlist')
@login_required
def wishlist():
    wishes = Wish.query.filter_by(user_id=current_user.id).order_by(Wish.bought, Wish.created_at.desc()).all()
    return render_template('wishlist.html', wishes=wishes)


@app.route('/wishlist/add', methods=['POST'])
@login_required
def wishlist_add():
    wish = Wish(user_id=current_user.id, name=request.form['name'],
                notes=request.form.get('notes', ''), priority=request.form.get('priority', 'medium'))
    db.session.add(wish)
    db.session.commit()
    flash('✅ Добавлено в хотелки!')
    return redirect(url_for('wishlist'))


@app.route('/wishlist/<int:id>/toggle')
@login_required
def wishlist_toggle(id):
    wish = Wish.query.get_or_404(id)
    if wish.user_id != current_user.id:
        return redirect(url_for('wishlist'))
    wish.bought = not wish.bought
    db.session.commit()
    return redirect(url_for('wishlist'))


@app.route('/wishlist/<int:id>/delete')
@login_required
def wishlist_delete(id):
    wish = Wish.query.get_or_404(id)
    if wish.user_id == current_user.id:
        db.session.delete(wish)
        db.session.commit()
    return redirect(url_for('wishlist'))


# ==============================
# РАСХОДЫ
# ==============================

@app.route('/expenses')
@login_required
def expenses():
    exps = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.created_at.desc()).all()
    total = sum(e.amount for e in exps)
    by_category = {}
    for e in exps:
        by_category[e.category] = by_category.get(e.category, 0) + e.amount
    return render_template('expenses.html', expenses=exps, total=total, by_category=by_category)


@app.route('/expenses/add', methods=['POST'])
@login_required
def expenses_add():
    exp = Expense(user_id=current_user.id, category=request.form['category'],
                  name=request.form['name'], amount=float(request.form['amount']))
    db.session.add(exp)
    db.session.commit()
    flash('✅ Расход добавлен!')
    return redirect(url_for('expenses'))


@app.route('/expenses/<int:id>/delete')
@login_required
def expenses_delete(id):
    exp = Expense.query.get_or_404(id)
    if exp.user_id == current_user.id:
        db.session.delete(exp)
        db.session.commit()
    return redirect(url_for('expenses'))


# ==============================
# РАЗМНОЖЕНИЕ
# ==============================

@app.route('/propagation')
@login_required
def propagation():
    plants = Plant.query.filter_by(user_id=current_user.id).all()
    parents = [p for p in plants if Plant.query.filter_by(parent_id=p.id).count() > 0]
    children = [p for p in plants if p.parent_id is not None]
    return render_template('propagation.html', parents=parents, children=children, all_plants=plants)


# ==============================
# КОНТЕКСТ
# ==============================

@app.context_processor
def inject_globals():
    water_count = 0
    if current_user.is_authenticated:
        plants = Plant.query.filter_by(user_id=current_user.id).all()
        today = date.today()
        for p in plants:
            water_int = p.water_interval or 3
            if p.last_watered:
                if p.last_watered + timedelta(days=water_int) <= today:
                    water_count += 1
            else:
                water_count += 1
    return dict(water_alert=water_count)


# ==============================
# ЗАПУСК
# ==============================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)