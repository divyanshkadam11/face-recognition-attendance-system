import os
import cv2
import numpy as np
import face_recognition
from flask import Flask, render_template, request, redirect, flash, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from datetime import datetime, date

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['UPLOAD_FOLDER'] = 'static/faces/'

# Email config (replace with your real credentials)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 465
app.config['MAIL_USERNAME'] = 'markattendance39@gmail.com'
app.config['MAIL_PASSWORD'] = 'ayushdivyansh'
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USE_SSL'] = True

db = SQLAlchemy(app)
mail = Mail(app)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    roll_number = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    face_encoding = db.Column(db.PickleType, nullable=False)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    lecture = db.Column(db.String(120), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        roll = request.form['roll']
        email = request.form['email']
        file = request.files['faceimg']
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{roll}_{name}.jpg")
        file.save(save_path)
        image = face_recognition.load_image_file(save_path)
        enc = face_recognition.face_encodings(image)
        if not enc:
            flash("No face detected. Try again.")
            return render_template('register.html')
        encoding = enc[0]
        student = Student(name=name, roll_number=roll, email=email, face_encoding=encoding)
        db.session.add(student)
        db.session.commit()
        flash('Registered successfully.')
        return redirect(url_for('home'))
    return render_template('register.html')

@app.route('/attendance', methods=['GET', 'POST'])
def attendance():
    if request.method == 'POST':
        roll = request.form['roll']
        lecture = request.form['lecture']
        file = request.files['faceimg']
        tmp_path = os.path.join('static/faces/', "tmp.jpg")
        file.save(tmp_path)
        student = Student.query.filter_by(roll_number=roll).first()
        if not student:
            flash("Student not registered.")
            return render_template('attendance.html')
        image = face_recognition.load_image_file(tmp_path)
        enc = face_recognition.face_encodings(image)
        if not enc:
            flash("No face detected.")
            return render_template('attendance.html')
        match = face_recognition.compare_faces([student.face_encoding], enc[0])
        if match[0]:
            attendance = Attendance(student_id=student.id, lecture=lecture)
            db.session.add(attendance)
            db.session.commit()
            flash("Attendance marked.")
        else:
            flash("Face does not match.")
        return redirect(url_for('home'))
    return render_template('attendance.html')

@app.route('/report')
def report():
    today = datetime.now()
    current_month = today.month
    current_year = today.year
    students = Student.query.all()
    summary = []
    for s in students:
        records = Attendance.query.filter(
            Attendance.student_id == s.id,
            Attendance.timestamp.month == current_month,
            Attendance.timestamp.year == current_year
        ).count()
        percent = int(records / 40 * 100) if records else 0  # adjust denominator as needed
        summary.append({"name": s.name, "roll": s.roll_number, "email": s.email, "attended": records, "percent": percent})
        if percent < 75:
            send_alert(s.email, s.name, percent)
    return render_template('report.html', summary=summary)

def send_alert(email, name, percent):
    msg = Message("Low Attendance Alert",
                  sender="noreply@site.com", recipients=[email])
    msg.body = f"Dear {name}, your attendance percentage is {percent}%. Please maintain >75% attendance."
    mail.send(msg)

if __name__ == '__main__':
    if not os.path.exists('static/faces'):
        os.makedirs('static/faces')
    db.create_all()
    app.run(debug=True)

